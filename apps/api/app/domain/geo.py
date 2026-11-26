"""Geographic primitives and the search-grid planner.

All functions are pure. Distances use the haversine formula on a spherical Earth (mean radius), which is
accurate to ~0.5 % — more than enough for tiling search areas of at most 50 km radius.

Grid planning
-------------
For each circular area we compute its bounding box and lay square cells of ``cell_m`` metres. Cell height in
degrees is constant (``cell_m / metres-per-degree-latitude``); cell width is computed **per row** using the
cosine of the row's centre latitude so that cells stay approximately square even at high latitudes. Cells
that do not intersect the circle are dropped (intersection = the point of the rectangle nearest to the circle
centre lies within the radius).

Limitations (validated, not silently mishandled):

* Areas whose bounding box crosses the antimeridian (±180°) are rejected with :class:`GeoValidationError`.
* Areas reaching beyond ±85° latitude are rejected (degenerate longitudes near the poles).
"""

from __future__ import annotations

import math
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field

EARTH_RADIUS_M = 6_371_008.8
"""Mean Earth radius (IUGG) in metres."""

METERS_PER_DEGREE_LAT = math.pi * EARTH_RADIUS_M / 180.0
"""≈ 111 195 m. Length of one degree of latitude on the spherical model."""

MIN_CELL_M = 250
"""Smallest cell side (metres). Saturated cells at this size are reported, not split further."""

MAX_ABS_LATITUDE = 85.0
"""Areas must stay within ±85° latitude."""

_INTERSECTION_TOLERANCE_M = 1.0


class GeoValidationError(ValueError):
    """Raised when an area cannot be planned (antimeridian crossing, polar area, too many cells…)."""

    def __init__(self, message: str, *, area_index: int | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.area_index = area_index


@dataclass(frozen=True, slots=True)
class LatLng:
    lat: float
    lng: float


@dataclass(frozen=True, slots=True)
class BBox:
    """Axis-aligned lat/lng rectangle. ``south < north`` and ``west < east`` (no antimeridian wrap)."""

    south: float
    west: float
    north: float
    east: float

    def __post_init__(self) -> None:
        if not (self.south < self.north and self.west < self.east):
            raise GeoValidationError(f"Invalid bounding box: {self}")

    @property
    def center(self) -> LatLng:
        return LatLng((self.south + self.north) / 2.0, (self.west + self.east) / 2.0)

    @property
    def height_m(self) -> float:
        return (self.north - self.south) * METERS_PER_DEGREE_LAT

    @property
    def width_m(self) -> float:
        """Width measured along the centre latitude."""
        return (self.east - self.west) * METERS_PER_DEGREE_LAT * math.cos(math.radians(self.center.lat))

    def contains(self, point: LatLng) -> bool:
        """Half-open containment (south/west inclusive, north/east exclusive) so adjacent cells don't overlap."""
        return self.south <= point.lat < self.north and self.west <= point.lng < self.east

    def nearest_point(self, point: LatLng) -> LatLng:
        """Point of the rectangle nearest to ``point`` (clamped in lat/lng space)."""
        return LatLng(
            min(max(point.lat, self.south), self.north),
            min(max(point.lng, self.west), self.east),
        )

    def intersects(self, other: BBox) -> bool:
        return not (
            other.west >= self.east
            or other.east <= self.west
            or other.south >= self.north
            or other.north <= self.south
        )


@dataclass(frozen=True, slots=True)
class CircleArea:
    center: LatLng
    radius_m: float
    label: str | None = None

    def __post_init__(self) -> None:
        if not (-90.0 <= self.center.lat <= 90.0 and -180.0 <= self.center.lng <= 180.0):
            raise GeoValidationError("Circle centre is outside valid latitude/longitude ranges")
        if self.radius_m <= 0:
            raise GeoValidationError("Circle radius must be positive")


@dataclass(frozen=True, slots=True)
class GridCell:
    """One rectangular search cell. ``size_m`` is the nominal side length in metres."""

    id: str
    area_index: int
    depth: int
    bbox: BBox
    size_m: float
    parent_id: str | None = None


@dataclass(frozen=True, slots=True)
class GridPlan:
    initial_cell_m: int
    cells: list[GridCell]
    area_km2: float
    """Sum of the individual circle areas (overlaps are counted twice)."""
    warnings: list[str] = field(default_factory=list)


# --------------------------------------------------------------------------------------------- distances


def haversine_m(a: LatLng, b: LatLng) -> float:
    """Great-circle distance in metres between two points."""
    lat1, lat2 = math.radians(a.lat), math.radians(b.lat)
    dlat = lat2 - lat1
    dlng = math.radians(b.lng - a.lng)
    h = math.sin(dlat / 2.0) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlng / 2.0) ** 2
    return 2.0 * EARTH_RADIUS_M * math.asin(min(1.0, math.sqrt(h)))


def meters_to_lat_degrees(meters: float) -> float:
    return meters / METERS_PER_DEGREE_LAT


def meters_to_lng_degrees(meters: float, at_lat: float) -> float:
    """Degrees of longitude spanning ``meters`` at latitude ``at_lat`` (latitude-corrected)."""
    cos_lat = math.cos(math.radians(at_lat))
    if cos_lat < 1e-9:
        raise GeoValidationError("Longitude span is undefined at the poles")
    return meters / (METERS_PER_DEGREE_LAT * cos_lat)


def circle_area_km2(radius_m: float) -> float:
    """Area of a spherical cap with geodesic radius ``radius_m`` (≈ πr² for small radii), in km²."""
    return 2.0 * math.pi * EARTH_RADIUS_M**2 * (1.0 - math.cos(radius_m / EARTH_RADIUS_M)) / 1e6


def point_in_circle(point: LatLng, circle: CircleArea) -> bool:
    return haversine_m(point, circle.center) <= circle.radius_m


def filter_points_in_areas(points: Iterable[LatLng], areas: Sequence[CircleArea]) -> list[LatLng]:
    """Keep only the points that fall inside at least one area (step 4 of the acquisition engine)."""
    return [p for p in points if any(point_in_circle(p, a) for a in areas)]


# --------------------------------------------------------------------------------------------- bboxes


def bbox_for_circle(circle: CircleArea) -> BBox:
    """Bounding box of a circle.

    The longitude half-span is computed at the latitude edge farthest from the equator (where a degree of
    longitude is shortest), so the box always fully contains the circle.

    Raises :class:`GeoValidationError` for polar areas or antimeridian crossings.
    """
    dlat = meters_to_lat_degrees(circle.radius_m)
    south, north = circle.center.lat - dlat, circle.center.lat + dlat
    if north > MAX_ABS_LATITUDE or south < -MAX_ABS_LATITUDE:
        raise GeoValidationError(
            f"Search areas must stay within ±{MAX_ABS_LATITUDE:g}° latitude (polar areas are not supported)"
        )
    widest_lat = max(abs(south), abs(north))
    dlng = meters_to_lng_degrees(circle.radius_m, widest_lat)
    west, east = circle.center.lng - dlng, circle.center.lng + dlng
    if west < -180.0 or east > 180.0:
        raise GeoValidationError("Search areas crossing the antimeridian (±180° longitude) are not supported")
    return BBox(south=south, west=west, north=north, east=east)


def cell_intersects_circle(bbox: BBox, circle: CircleArea) -> bool:
    """True when the rectangle and the circle overlap (nearest point of the rectangle within the radius)."""
    nearest = bbox.nearest_point(circle.center)
    return haversine_m(nearest, circle.center) <= circle.radius_m + _INTERSECTION_TOLERANCE_M


# --------------------------------------------------------------------------------------------- planning


def auto_initial_cell_m(radius_m: float) -> int:
    """Heuristic initial cell side for a circle radius.

    Smaller areas get finer cells (more precise filtering, better recall for dense cores); large areas
    start coarse and rely on adaptive subdivision so sparse regions stay cheap.

    ====================  ===========
    radius                cell side
    ====================  ===========
    ≤ 2 km                500 m
    ≤ 5 km                1 000 m
    ≤ 15 km               2 000 m
    ≤ 30 km               4 000 m
    > 30 km               5 000 m
    ====================  ===========
    """
    if radius_m <= 2_000:
        return 500
    if radius_m <= 5_000:
        return 1_000
    if radius_m <= 15_000:
        return 2_000
    if radius_m <= 30_000:
        return 4_000
    return 5_000


def _cells_for_circle(circle: CircleArea, area_index: int, cell_m: float) -> list[GridCell]:
    box = bbox_for_circle(circle)
    dlat = meters_to_lat_degrees(cell_m)
    rows = max(1, math.ceil((box.north - box.south) / dlat - 1e-9))
    # Centre the grid vertically on the circle so the layout is symmetric.
    grid_south = circle.center.lat - rows * dlat / 2.0
    cells: list[GridCell] = []
    for r in range(rows):
        south = grid_south + r * dlat
        north = south + dlat
        row_lat = (south + north) / 2.0
        dlng = meters_to_lng_degrees(cell_m, row_lat)
        cols = max(1, math.ceil((box.east - box.west) / dlng - 1e-9))
        grid_west = circle.center.lng - cols * dlng / 2.0
        for c in range(cols):
            west = grid_west + c * dlng
            cell_box = BBox(south=south, west=west, north=north, east=west + dlng)
            if cell_intersects_circle(cell_box, circle):
                cells.append(
                    GridCell(
                        id=f"a{area_index}-r{r}-c{c}",
                        area_index=area_index,
                        depth=0,
                        bbox=cell_box,
                        size_m=cell_m,
                    )
                )
    return cells


def plan_grid(
    areas: Sequence[CircleArea],
    initial_cell_m: float | None = None,
    *,
    max_cells: int | None = None,
) -> GridPlan:
    """Lay the initial (depth-0) grid over all areas.

    ``initial_cell_m=None`` selects :func:`auto_initial_cell_m` from the largest radius. Raises
    :class:`GeoValidationError` if an area is invalid or the plan exceeds ``max_cells``.
    """
    if not areas:
        raise GeoValidationError("At least one area is required")
    cell_m = (
        int(initial_cell_m)
        if initial_cell_m is not None
        else auto_initial_cell_m(max(a.radius_m for a in areas))
    )
    if cell_m < MIN_CELL_M:
        raise GeoValidationError(f"Cell size must be at least {MIN_CELL_M} m")

    cells: list[GridCell] = []
    for index, area in enumerate(areas):
        try:
            cells.extend(_cells_for_circle(area, index, cell_m))
        except GeoValidationError as exc:
            raise GeoValidationError(f"Area {index}: {exc.message}", area_index=index) from exc
        if max_cells is not None and len(cells) > max_cells:
            raise GeoValidationError(
                f"The plan would need more than {max_cells} cells; increase the initial cell size or "
                "reduce the search radius",
                area_index=index,
            )

    warnings: list[str] = []
    for i in range(len(areas)):
        for j in range(i + 1, len(areas)):
            a, b = areas[i], areas[j]
            if haversine_m(a.center, b.center) < a.radius_m + b.radius_m:
                warnings.append(
                    f"Areas {i} and {j} overlap; overlapping cells are searched more than once "
                    "(results are de-duplicated)."
                )
    return GridPlan(
        initial_cell_m=cell_m,
        cells=cells,
        area_km2=sum(circle_area_km2(a.radius_m) for a in areas),
        warnings=warnings,
    )


def can_subdivide(cell: GridCell, min_cell_m: float = MIN_CELL_M) -> bool:
    """A cell may be split while its children would still be at least ``min_cell_m`` wide."""
    return cell.size_m / 2.0 >= min_cell_m


def subdivide(cell: GridCell) -> list[GridCell]:
    """Split a cell into four equal quadrants (SW, SE, NW, NE) at its lat/lng midpoint."""
    b = cell.bbox
    mid_lat = (b.south + b.north) / 2.0
    mid_lng = (b.west + b.east) / 2.0
    quads = [
        BBox(b.south, b.west, mid_lat, mid_lng),
        BBox(b.south, mid_lng, mid_lat, b.east),
        BBox(mid_lat, b.west, b.north, mid_lng),
        BBox(mid_lat, mid_lng, b.north, b.east),
    ]
    return [
        GridCell(
            id=f"{cell.id}.{q}",
            area_index=cell.area_index,
            depth=cell.depth + 1,
            bbox=box,
            size_m=cell.size_m / 2.0,
            parent_id=cell.id,
        )
        for q, box in enumerate(quads)
    ]
