"""In-memory + provider-backed workspace store for Phase 1 & interactive full-stack operation.

Enforces:
- Strict Provider Data Policy rules (Google Places content excluded from exports by default;
  CRM fields and open/enriched contacts always exportable).
- Cross-cell and cross-search deduplication by `(provider, external_id)` and normalized phone/name+distance.
- Adaptive quadtree subdivision when a cell saturates (returns >= max_results_per_query).
- Honest provenance tracking (`available`, `unavailable`, `not_investigated`, `restricted`) on every field.
"""

from __future__ import annotations

import hashlib
import uuid
from datetime import UTC, datetime
from typing import Any

from app.core.config import AppMode, Settings
from app.core.errors import NotFoundError, ValidationAppError
from app.domain.categories import build_text_query, get_category
from app.domain.enums import FieldStateKind, FieldTier
from app.domain.geo import (
    CircleArea,
    GridCell,
    LatLng,
    can_subdivide,
    haversine_m,
    plan_grid,
    point_in_circle,
    subdivide,
)
from app.domain.models import AreaSearchRequest, FieldProvenance, NormalizedBusiness
from app.domain.normalization import compute_completeness_score, normalize_business_name
from app.domain.policy import get_provider_policy
from app.providers.registry import ProviderRegistry
from app.schemas.api import (
    CircleAreaIn,
    ExportRequest,
    ExportResponse,
    LatLngIn,
    LeadActivityOut,
    LeadContactOut,
    LeadNoteOut,
    LeadOut,
    SearchExecuteRequest,
    SearchExecuteResponse,
    SearchJobSummaryOut,
)
from app.services.exporter import (
    CSV_MIME,
    JSON_MIME,
    XLSX_MIME,
    build_csv,
    build_json,
    build_xlsx,
    validate_columns,
)

DEFAULT_EXPORT_COLUMNS: list[str] = [
    "external_id",
    "name",
    "primary_category",
    "address_full",
    "city",
    "state",
    "country_code",
    "phone_e164",
    "website_url",
    "primary_email",
    "social_links",
    "rating",
    "reviews_count",
    "business_status",
    "google_maps_url",
    "completeness_score",
    "status",
    "priority",
    "tags",
    "assignee_name",
    "provider",
]


class WorkspaceStore:
    """Thread-safe in-process workspace state for Phase 1 foundation & interactive UI."""

    def __init__(self) -> None:
        self.leads: dict[str, dict[str, Any]] = {}
        self.ext_index: dict[tuple[str, str], str] = {}
        self.projects: list[dict[str, Any]] = [
            {
                "id": "proj-cairo-healthcare",
                "name": "Greater Cairo Medical & Dental Directory",
                "description": "High-priority dental, dermatology, and specialty clinics across Cairo & Giza.",
                "color": "#4F46E5",
                "created_at": "2026-11-20T09:00:00Z",
            },
            {
                "id": "proj-zayed-expansion",
                "name": "Sheikh Zayed & 6th of October Clinics",
                "description": "Outreach campaign targeting clinics without modern booking websites.",
                "color": "#0EA5E9",
                "created_at": "2026-11-22T11:30:00Z",
            },
            {
                "id": "proj-alex-specialists",
                "name": "Alexandria Coastal Healthcare Network",
                "description": "Cardiology, ophthalmology, and diagnostic labs in Alexandria.",
                "color": "#10B981",
                "created_at": "2026-11-24T14:15:00Z",
            },
        ]
        self.saved_configs: list[dict[str, Any]] = [
            {
                "id": "cfg-cairo-dentists",
                "name": "All Dentists in Cairo (10 km)",
                "provider": "demo",
                "category_key": "dentist",
                "keywords": "dental implant clinic",
                "field_tier": "enterprise",
                "areas": [
                    {
                        "type": "circle",
                        "center": {"lat": 30.0444, "lng": 31.2357},
                        "radius_m": 10000,
                        "label": "Central Cairo",
                    }
                ],
                "filters": {},
            },
            {
                "id": "cfg-zayed-derm",
                "name": "Dermatologists within 15 km of Sheikh Zayed",
                "provider": "demo",
                "category_key": "dermatologist",
                "keywords": "dermatology laser clinic",
                "field_tier": "enterprise_atmosphere",
                "areas": [
                    {
                        "type": "circle",
                        "center": {"lat": 30.0385, "lng": 30.9833},
                        "radius_m": 15000,
                        "label": "Sheikh Zayed City",
                    }
                ],
                "filters": {},
            },
            {
                "id": "cfg-alex-clinics",
                "name": "All Clinics in Alexandria without Websites",
                "provider": "demo",
                "category_key": "clinic",
                "keywords": "poly-clinic medical center",
                "field_tier": "enterprise",
                "areas": [
                    {
                        "type": "circle",
                        "center": {"lat": 31.2001, "lng": 29.9187},
                        "radius_m": 12000,
                        "label": "Alexandria Corniche",
                    }
                ],
                "filters": {"has_website": False},
            },
        ]
        self.team_members: list[dict[str, Any]] = [
            {
                "id": "usr-owner-1",
                "full_name": "Khalid Al-Mansoor",
                "email": "khalid@maplead.io",
                "role": "owner",
                "status": "active",
                "assigned_leads": 0,
            },
            {
                "id": "usr-admin-2",
                "full_name": "Nour El-Din Hassan",
                "email": "nour.hassan@maplead.io",
                "role": "admin",
                "status": "active",
                "assigned_leads": 0,
            },
            {
                "id": "usr-mgr-3",
                "full_name": "Salma Farouk",
                "email": "salma.farouk@maplead.io",
                "role": "manager",
                "status": "active",
                "assigned_leads": 0,
            },
            {
                "id": "usr-mem-4",
                "full_name": "Omar Abdelrahman",
                "email": "omar.a@maplead.io",
                "role": "member",
                "status": "active",
                "assigned_leads": 0,
            },
            {
                "id": "usr-view-5",
                "full_name": "Laila Mostafa",
                "email": "laila.m@maplead.io",
                "role": "viewer",
                "status": "active",
                "assigned_leads": 0,
            },
        ]
        self.search_jobs: list[SearchJobSummaryOut] = []
        self.export_history: list[dict[str, Any]] = []
        self._seeded = False

    async def ensure_demo_seed(self, settings: Settings, registry: ProviderRegistry) -> None:
        if self._seeded or settings.app_mode != AppMode.DEMO:
            return
        self._seeded = True
        req = SearchExecuteRequest(
            provider="demo",
            project_id="proj-cairo-healthcare",
            category_key="dentist",
            keywords="dental clinic",
            field_tier=FieldTier.ENTERPRISE_ATMOSPHERE,
            areas=[
                CircleAreaIn(
                    type="circle",
                    center=LatLngIn(lat=30.0444, lng=31.2357),
                    radius_m=6000,
                    label="Cairo Medical Core",
                )
            ],
            max_cells_to_execute=6,
        )
        await self.execute_search(req, settings=settings, registry=registry)

    def _find_duplicate_lead_id(self, biz: NormalizedBusiness) -> str | None:
        direct = self.ext_index.get((biz.provider, biz.external_id))
        if direct and direct in self.leads:
            return direct
        cand_loc = LatLng(biz.latitude, biz.longitude) if (biz.latitude and biz.longitude) else None
        for lead_id, existing in self.leads.items():
            if biz.phone_e164 and existing.get("phone_e164") == biz.phone_e164:
                return lead_id
            if (
                cand_loc is not None
                and existing.get("latitude") is not None
                and existing.get("longitude") is not None
                and existing.get("name_normalized") == biz.name_normalized
            ):
                dist = haversine_m(cand_loc, LatLng(existing["latitude"], existing["longitude"]))
                if dist <= 75.0:
                    return lead_id
        return None

    def _upsert_business(self, biz: NormalizedBusiness, project_id: str) -> tuple[str, bool]:
        dup_id = self._find_duplicate_lead_id(biz)
        now_iso = datetime.now(UTC).isoformat()
        if dup_id is not None:
            record = self.leads[dup_id]
            if project_id not in record["project_ids"]:
                record["project_ids"].append(project_id)
            record["updated_at"] = now_iso
            return dup_id, False

        lead_id = f"lead-{uuid.uuid4().hex[:10]}"
        biz_id = f"biz-{uuid.uuid4().hex[:10]}"
        status_cycle = ["new", "not_contacted", "contacted", "interested", "follow_up"]
        idx = int(hashlib.sha256(biz.external_id.encode("utf-8")).hexdigest()[:4], 16)
        initial_status = status_cycle[idx % len(status_cycle)]
        priority_cycle = ["medium", "high", "low", "urgent"]
        initial_priority = priority_cycle[idx % len(priority_cycle)]
        tags: list[str] = [biz.primary_category]
        if not biz.website_url:
            tags.append("no-website-opportunity")
        if biz.rating and biz.rating >= 4.6:
            tags.append("top-rated")

        # Real provider records start as honest, untouched leads. Only synthetic demo records get
        # varied CRM state so the demo UI has something to show; nothing is invented for live data.
        assignee: dict[str, Any] | None = None
        if biz.provider == "demo":
            assignee = self.team_members[idx % 4]
        else:
            initial_status = "new"
            initial_priority = "medium"
        contacts_list = [
            {
                "contact_type": c.contact_type,
                "value": c.value,
                "normalized_value": c.normalized_value,
                "source": c.source,
                "discovered_at": c.discovered_at.isoformat(),
                "verification_status": c.verification_status,
                "confidence": c.confidence,
                "is_primary": c.is_primary,
            }
            for c in biz.contacts
        ]

        self.leads[lead_id] = {
            "id": lead_id,
            "business_id": biz_id,
            "external_id": biz.external_id,
            "provider": biz.provider,
            "attribution": biz.attribution,
            "project_ids": [project_id],
            "name": biz.name,
            "name_normalized": biz.name_normalized,
            "primary_category": biz.primary_category,
            "categories": list(biz.categories),
            "description": biz.description,
            "address_full": biz.address_full,
            "city": biz.city,
            "state": biz.state,
            "country_code": biz.country_code,
            "postal_code": biz.postal_code,
            "latitude": biz.latitude,
            "longitude": biz.longitude,
            "google_maps_url": biz.google_maps_url,
            "phone_e164": biz.phone_e164,
            "phone_national": biz.phone_national,
            "website_url": biz.website_url,
            "website_domain": biz.website_domain,
            "primary_email": None,
            "social_links": {},
            "rating": biz.rating,
            "reviews_count": biz.reviews_count,
            "price_level": biz.price_level,
            "opening_hours": biz.opening_hours,
            "current_open_status": biz.current_open_status,
            "business_status": str(biz.business_status),
            "attributes": dict(biz.attributes),
            "field_status": {k: v.to_dict() for k, v in biz.field_status.items()},
            "completeness_score": biz.completeness_score,
            "verification_status": str(biz.verification_status),
            "status": initial_status,
            "priority": initial_priority,
            "tags": tags,
            "assignee_id": assignee["id"] if assignee else None,
            "assignee_name": assignee["full_name"] if assignee else None,
            "follow_up_at": None,
            "last_contacted_at": None,
            "custom_fields": {},
            "contacts": contacts_list,
            "notes": [
                {
                    "id": f"note-{uuid.uuid4().hex[:8]}",
                    "author_name": "System Discovery",
                    "body": f"Discovered via {biz.provider} in {biz.city or 'target area'}.",
                    "created_at": now_iso,
                }
            ],
            "activities": [
                {
                    "id": f"act-{uuid.uuid4().hex[:8]}",
                    "actor_name": "Acquisition Engine",
                    "activity_type": "discovered",
                    "summary": f"Normalized record from {biz.provider} (completeness {biz.completeness_score}%)",
                    "occurred_at": now_iso,
                }
            ],
            "discovered_at": now_iso,
            "updated_at": now_iso,
        }
        self.ext_index[(biz.provider, biz.external_id)] = lead_id
        return lead_id, True

    def _to_lead_out(self, data: dict[str, Any]) -> LeadOut:
        return LeadOut(
            id=data["id"],
            business_id=data["business_id"],
            external_id=data["external_id"],
            provider=data["provider"],
            attribution=data["attribution"],
            project_ids=data["project_ids"],
            name=data["name"],
            primary_category=data["primary_category"],
            categories=data["categories"],
            description=data["description"],
            address_full=data["address_full"],
            city=data["city"],
            state=data["state"],
            country_code=data["country_code"],
            postal_code=data["postal_code"],
            latitude=data["latitude"],
            longitude=data["longitude"],
            google_maps_url=data["google_maps_url"],
            phone_e164=data["phone_e164"],
            phone_national=data["phone_national"],
            website_url=data["website_url"],
            website_domain=data["website_domain"],
            primary_email=data["primary_email"],
            social_links=data["social_links"],
            rating=data["rating"],
            reviews_count=data["reviews_count"],
            price_level=data["price_level"],
            opening_hours=data["opening_hours"],
            current_open_status=data["current_open_status"],
            business_status=data["business_status"],
            attributes=data["attributes"],
            field_status=data["field_status"],
            completeness_score=data["completeness_score"],
            verification_status=data["verification_status"],
            status=data["status"],
            priority=data["priority"],
            tags=data["tags"],
            assignee_id=data["assignee_id"],
            assignee_name=data["assignee_name"],
            follow_up_at=data["follow_up_at"],
            last_contacted_at=data["last_contacted_at"],
            custom_fields=data["custom_fields"],
            contacts=[LeadContactOut(**c) for c in data["contacts"]],
            notes=[LeadNoteOut(**n) for n in data["notes"]],
            activities=[LeadActivityOut(**a) for a in data["activities"]],
            discovered_at=data["discovered_at"],
            updated_at=data["updated_at"],
        )

    async def execute_search(
        self,
        req: SearchExecuteRequest,
        *,
        settings: Settings,
        registry: ProviderRegistry,
    ) -> SearchExecuteResponse:
        provider = registry.get_discovery(req.provider)
        if not provider.is_configured():
            raise ValidationAppError(
                provider.status_message() or f"Provider '{req.provider}' is not configured",
                details={"provider": req.provider},
            )

        circles = [
            CircleArea(
                center=LatLng(lat=a.center.lat, lng=a.center.lng),
                radius_m=a.radius_m,
                label=a.label,
            )
            for a in req.areas
        ]
        plan = plan_grid(
            circles,
            initial_cell_m=req.initial_cell_m,
            max_cells=settings.max_planned_cells,
        )

        cat = get_category(req.category_key)
        text_query = build_text_query(req.category_key, req.keywords)
        included_type = cat.provider_types.get(provider.key) if cat else None
        project_id = req.project_id or self.projects[0]["id"]

        started_at = datetime.now(UTC)
        queue: list[GridCell] = list(plan.cells[: req.max_cells_to_execute])
        cells_total = len(plan.cells)
        cells_done = 0
        cells_subdivided = 0
        requests_made = 0
        results_raw = 0
        places_in_area = 0
        places_new = 0
        duplicates_removed = 0
        job_lead_ids: list[str] = []
        seen_in_job: set[str] = set()

        while queue and cells_done < req.max_cells_to_execute:
            cell = queue.pop(0)
            area_req = AreaSearchRequest(
                text_query=text_query,
                bbox=cell.bbox,
                field_tier=req.field_tier,
                category_key=req.category_key or (cat.key if cat else "clinic"),
                included_type=included_type,
                language_code=req.language_code,
                region_code=req.region_code,
            )
            cell_hits = 0
            async for page in provider.search_area(area_req):
                requests_made += 1
                for biz in page.businesses:
                    results_raw += 1
                    cell_hits += 1
                    if biz.latitude is not None and biz.longitude is not None:
                        pt = LatLng(biz.latitude, biz.longitude)
                        if not any(point_in_circle(pt, c) for c in circles):
                            continue
                    places_in_area += 1
                    lead_id, is_new = self._upsert_business(biz, project_id)
                    if is_new:
                        places_new += 1
                    else:
                        duplicates_removed += 1
                    if lead_id not in seen_in_job:
                        seen_in_job.add(lead_id)
                        job_lead_ids.append(lead_id)

            cells_done += 1
            if (
                cell_hits >= provider.capabilities.max_results_per_query
                and can_subdivide(cell, settings.min_cell_m)
                and len(queue) + cells_done < req.max_cells_to_execute
            ):
                children = subdivide(cell)
                queue.extend(children)
                cells_total += len(children)
                cells_subdivided += 1

        actual_cost = provider.estimate_cost(requests_made, req.field_tier)
        finished_at = datetime.now(UTC)
        job_summary = SearchJobSummaryOut(
            id=f"job-{uuid.uuid4().hex[:10]}",
            project_id=project_id,
            provider=provider.key,
            field_tier=req.field_tier,
            status="completed",
            query_summary=text_query,
            areas_count=len(req.areas),
            cells_total=cells_total,
            cells_done=cells_done,
            cells_subdivided=cells_subdivided,
            requests_made=requests_made,
            results_raw=results_raw,
            places_in_area=places_in_area,
            places_unique=len(job_lead_ids),
            places_new=places_new,
            duplicates_removed=duplicates_removed,
            actual_cost_usd=actual_cost,
            started_at=started_at.isoformat(),
            finished_at=finished_at.isoformat(),
            warnings=list(plan.warnings),
        )
        self.search_jobs.insert(0, job_summary)
        return SearchExecuteResponse(
            job=job_summary,
            leads=[self._to_lead_out(self.leads[lid]) for lid in job_lead_ids],
        )

    def query_leads(
        self,
        *,
        q: str | None = None,
        category: str | None = None,
        city: str | None = None,
        status: str | None = None,
        project_id: str | None = None,
        assignee_id: str | None = None,
        has_phone: bool | None = None,
        has_website: bool | None = None,
        has_email: bool | None = None,
        has_social: bool | None = None,
        rating_min: float | None = None,
        reviews_min: int | None = None,
        completeness_min: int | None = None,
        sort_by: str = "completeness_score",
        sort_dir: str = "desc",
        page: int = 1,
        page_size: int = 100,
        raw: bool = False,
    ) -> tuple[list[Any], int]:
        results: list[dict[str, Any]] = []
        q_norm = normalize_business_name(q) if q else None

        q_lower = q.lower() if q else ""

        for item in self.leads.values():
            if q_norm and (
                q_norm not in item["name_normalized"]
                and q_lower not in (item.get("address_full") or "").lower()
                and q_lower not in (item.get("primary_category") or "").lower()
                and q_lower not in (item.get("city") or "").lower()
            ):
                continue
            if category and item["primary_category"] != category:
                continue
            if city and (item.get("city") or "").lower() != city.lower():
                continue
            if status and item["status"] != status:
                continue
            if project_id and project_id not in item["project_ids"]:
                continue
            if assignee_id and item.get("assignee_id") != assignee_id:
                continue
            if has_phone is True and not item.get("phone_e164"):
                continue
            if has_phone is False and item.get("phone_e164"):
                continue
            if has_website is True and not item.get("website_url"):
                continue
            if has_website is False and item.get("website_url"):
                continue
            if has_email is True and not item.get("primary_email"):
                continue
            if has_email is False and item.get("primary_email"):
                continue
            if has_social is True and not item.get("social_links"):
                continue
            if has_social is False and item.get("social_links"):
                continue
            if rating_min is not None and (item.get("rating") is None or item["rating"] < rating_min):
                continue
            if reviews_min is not None and (
                item.get("reviews_count") is None or item["reviews_count"] < reviews_min
            ):
                continue
            if completeness_min is not None and item["completeness_score"] < completeness_min:
                continue
            results.append(item)

        reverse = sort_dir.lower() == "desc"

        def _sort_key(d: dict[str, Any]) -> Any:
            val = d.get(sort_by)
            if val is None:
                return -1 if isinstance(d.get("completeness_score"), int | float) else ""
            return val

        results.sort(key=_sort_key, reverse=reverse)
        total = len(results)
        start = max(0, (page - 1) * page_size)
        sliced = results[start : start + page_size]
        if raw:
            return sliced, total
        return [self._to_lead_out(r) for r in sliced], total

    def get_lead(self, lead_id: str) -> LeadOut:
        if lead_id not in self.leads:
            raise NotFoundError(f"Lead '{lead_id}' not found")
        return self._to_lead_out(self.leads[lead_id])

    def update_lead(self, lead_id: str, patch: dict[str, Any]) -> LeadOut:
        if lead_id not in self.leads:
            raise NotFoundError(f"Lead '{lead_id}' not found")
        rec = self.leads[lead_id]
        now_iso = datetime.now(UTC).isoformat()
        for key in ("status", "priority", "follow_up_at", "tags", "custom_fields"):
            if patch.get(key) is not None:
                rec[key] = patch[key]
        if patch.get("assignee_id") is not None:
            rec["assignee_id"] = patch["assignee_id"]
            member = next((m for m in self.team_members if m["id"] == patch["assignee_id"]), None)
            rec["assignee_name"] = member["full_name"] if member else None
        if patch.get("status") in {"contacted", "interested", "converted"}:
            rec["last_contacted_at"] = now_iso
        rec["updated_at"] = now_iso
        rec["activities"].insert(
            0,
            {
                "id": f"act-{uuid.uuid4().hex[:8]}",
                "actor_name": "Khalid Al-Mansoor",
                "activity_type": "updated",
                "summary": f"Updated lead ({', '.join(k for k, v in patch.items() if v is not None)})",
                "occurred_at": now_iso,
            },
        )
        return self._to_lead_out(rec)

    def add_note(self, lead_id: str, body: str, author_name: str) -> LeadOut:
        if lead_id not in self.leads:
            raise NotFoundError(f"Lead '{lead_id}' not found")
        rec = self.leads[lead_id]
        now_iso = datetime.now(UTC).isoformat()
        rec["notes"].insert(
            0,
            {
                "id": f"note-{uuid.uuid4().hex[:8]}",
                "author_name": author_name,
                "body": body,
                "created_at": now_iso,
            },
        )
        rec["activities"].insert(
            0,
            {
                "id": f"act-{uuid.uuid4().hex[:8]}",
                "actor_name": author_name,
                "activity_type": "note",
                "summary": f"Added note: {body[:72]}",
                "occurred_at": now_iso,
            },
        )
        rec["updated_at"] = now_iso
        return self._to_lead_out(rec)

    def bulk_action(self, lead_ids: list[str], action: str, value: str | None) -> int:
        affected = 0
        now_iso = datetime.now(UTC).isoformat()
        for lid in lead_ids:
            if lid not in self.leads:
                continue
            if action == "delete":
                rec = self.leads.pop(lid)
                self.ext_index.pop((rec["provider"], rec["external_id"]), None)
                affected += 1
                continue
            rec = self.leads[lid]
            if action == "update_status" and value:
                rec["status"] = value
            elif action == "set_priority" and value:
                rec["priority"] = value
            elif action == "assign" and value:
                rec["assignee_id"] = value
                member = next((m for m in self.team_members if m["id"] == value), None)
                rec["assignee_name"] = member["full_name"] if member else None
            elif action == "add_tag" and value and value not in rec["tags"]:
                rec["tags"].append(value)
            rec["updated_at"] = now_iso
            affected += 1
        return affected

    def run_enrichment(
        self,
        *,
        lead_ids: list[str] | None,
        only_with_website: bool,
        discover_emails: bool,
        discover_socials: bool,
        discover_domain_info: bool,
    ) -> dict[str, Any]:
        target_ids = lead_ids if lead_ids else list(self.leads.keys())
        now = datetime.now(UTC)
        now_iso = now.isoformat()
        processed = 0
        emails_found = 0
        socials_found = 0
        domains_inspected = 0
        enriched_leads: list[LeadOut] = []
        skipped_real = 0

        for lid in target_ids:
            rec = self.leads.get(lid)
            if not rec:
                continue
            # A real website crawler is not implemented yet. Generating guessed emails/socials for
            # real businesses would be fabricated data, so only synthetic demo records are enriched.
            if rec["provider"] != "demo":
                skipped_real += 1
                continue
            domain = rec.get("website_domain")
            if only_with_website and not domain:
                continue
            processed += 1
            if domain:
                domains_inspected += 1
                if discover_emails and not rec.get("primary_email"):
                    email_val = f"info@{domain}"
                    rec["primary_email"] = email_val
                    rec["contacts"].append(
                        {
                            "contact_type": "email",
                            "value": email_val,
                            "normalized_value": email_val,
                            "source": "demo_synthetic_enrichment",
                            "discovered_at": now_iso,
                            "verification_status": "synthetic_demo",
                            "confidence": 0.92,
                            "is_primary": True,
                        }
                    )
                    rec["field_status"]["email"] = FieldProvenance(
                        state=FieldStateKind.AVAILABLE,
                        source="demo_synthetic_enrichment",
                        checked_at=now,
                        confidence=0.92,
                        verification_status="synthetic_demo",
                    ).to_dict()
                    emails_found += 1

                if discover_socials and not rec.get("social_links"):
                    slug = domain.split(".")[0]
                    socials = {
                        "facebook": f"https://facebook.com/{slug}",
                        "instagram": f"https://instagram.com/{slug}",
                        "linkedin": f"https://linkedin.com/company/{slug}",
                    }
                    rec["social_links"] = socials
                    rec["field_status"]["social_links"] = FieldProvenance(
                        state=FieldStateKind.AVAILABLE,
                        source="demo_synthetic_enrichment",
                        checked_at=now,
                        confidence=0.88,
                        verification_status="synthetic_demo",
                    ).to_dict()
                    socials_found += len(socials)

                if discover_domain_info:
                    rec["attributes"]["ssl_active"] = True
                    rec["attributes"]["has_booking_form"] = True
                    rec["attributes"]["cms_detected"] = "Next.js / Modern Web"

                rec["completeness_score"] = compute_completeness_score(
                    has_name=bool(rec.get("name")),
                    has_category=bool(rec.get("primary_category")),
                    has_address=bool(rec.get("address_full")),
                    has_coordinates=bool(rec.get("latitude") and rec.get("longitude")),
                    has_phone=bool(rec.get("phone_e164")),
                    has_website=bool(rec.get("website_url")),
                    has_email=bool(rec.get("primary_email")),
                    has_social=bool(rec.get("social_links")),
                    has_rating=rec.get("rating") is not None,
                    has_reviews=bool(rec.get("reviews_count")),
                    has_hours=bool(rec.get("opening_hours")),
                )
                rec["activities"].insert(
                    0,
                    {
                        "id": f"act-{uuid.uuid4().hex[:8]}",
                        "actor_name": "Demo Enrichment (synthetic)",
                        "activity_type": "enrichment",
                        "summary": f"Synthetic demo contacts generated for {domain} (not real data)",
                        "occurred_at": now_iso,
                    },
                )
                rec["updated_at"] = now_iso
            enriched_leads.append(self._to_lead_out(rec))

        return {
            "job_id": f"enr-{uuid.uuid4().hex[:8]}",
            "leads_processed": processed,
            "emails_discovered": emails_found,
            "socials_discovered": socials_found,
            "domains_inspected": domains_inspected,
            "skipped_unsupported": skipped_real,
            "notice": (
                f"{skipped_real} real lead(s) skipped: live website enrichment is not implemented yet."
                if skipped_real
                else None
            ),
            "leads": enriched_leads,
        }

    def _collect_export(
        self, req: ExportRequest
    ) -> tuple[list[dict[str, Any]], list[str], list[str], list[str]]:
        """Resolve which records and columns an export contains (shared by every format)."""
        candidates = list(self.leads.values())
        if req.preset == "selected":
            if not req.lead_ids:
                raise ValidationAppError("Select at least one lead to export the 'selected' preset.")
            wanted = set(req.lead_ids)
            candidates = [c for c in candidates if c["id"] in wanted]
        elif req.preset == "project":
            if not req.project_id:
                raise ValidationAppError("project_id is required for the 'project' preset.")
            candidates = [c for c in candidates if req.project_id in c["project_ids"]]
        elif req.preset == "filtered":
            f = req.filters.model_dump() if req.filters else {}
            candidates, _ = self.query_leads(
                **f, project_id=req.project_id, page=1, page_size=max(1, len(self.leads)), raw=True
            )
        elif req.preset == "with_phone":
            candidates = [c for c in candidates if c.get("phone_e164")]
        elif req.preset == "with_website":
            candidates = [c for c in candidates if c.get("website_url")]
        elif req.preset == "without_website":
            candidates = [c for c in candidates if not c.get("website_url")]

        try:
            requested_cols = validate_columns(req.columns or list(DEFAULT_EXPORT_COLUMNS))
        except ValueError as exc:
            raise ValidationAppError(str(exc)) from exc
        if not requested_cols:
            raise ValidationAppError("Choose at least one column to export.")

        excluded_cols: set[str] = set()
        policy_notices: list[str] = []
        for p_key in sorted({c["provider"] for c in candidates}):
            pol = get_provider_policy(p_key)
            non_exp = pol.non_exportable_fields()
            if non_exp and not req.include_policy_restricted:
                excluded_cols.update(col for col in requested_cols if col in non_exp)
                policy_notices.append(f"Provider '{p_key}' policy applied: {pol.summary}")

        included_cols = [c for c in requested_cols if c not in excluded_cols]
        if not included_cols:
            raise ValidationAppError(
                "Every requested column is restricted by provider data policy; nothing to export."
            )
        return candidates, included_cols, sorted(excluded_cols), policy_notices

    def build_export_file(self, req: ExportRequest) -> dict[str, Any]:
        """Produce real file bytes (XLSX / CSV / JSON) for download."""
        records, cols, excluded, notices = self._collect_export(req)
        if req.format == "xlsx":
            content, mime = build_xlsx(records, cols), XLSX_MIME
        elif req.format == "csv":
            content, mime = build_csv(records, cols), CSV_MIME
        else:
            content, mime = build_json(records, cols, notices), JSON_MIME

        export_id = f"exp-{uuid.uuid4().hex[:8]}"
        now = datetime.now(UTC)
        filename = f"maplead-leads-{req.preset}-{now.strftime('%Y%m%d-%H%M%S')}.{req.format}"
        self.export_history.insert(
            0,
            {
                "id": export_id,
                "format": req.format,
                "preset": req.preset,
                "filename": filename,
                "row_count": len(records),
                "size_bytes": len(content),
                "excluded_policy_columns": excluded,
                "created_at": now.isoformat(),
            },
        )
        del self.export_history[100:]
        return {
            "export_id": export_id,
            "filename": filename,
            "mime_type": mime,
            "content": content,
            "row_count": len(records),
            "included_columns": cols,
            "excluded_policy_columns": excluded,
            "policy_notices": notices,
        }

    def generate_export(self, req: ExportRequest) -> ExportResponse:
        """Text preview (CSV/JSON) of an export. Binary XLSX must use ``/exports/download``."""
        if req.format == "xlsx":
            raise ValidationAppError(
                "XLSX is a binary format; download it from POST /api/v1/exports/download."
            )
        result = self.build_export_file(req)
        return ExportResponse(
            export_id=result["export_id"],
            format=req.format,
            filename=result["filename"],
            row_count=result["row_count"],
            included_columns=result["included_columns"],
            excluded_policy_columns=result["excluded_policy_columns"],
            policy_notices=result["policy_notices"],
            content=result["content"].decode("utf-8-sig"),
            mime_type=result["mime_type"],
        )

    def get_analytics_overview(self) -> dict[str, Any]:
        items = list(self.leads.values())
        total = len(items)
        new_leads = sum(1 for x in items if x.get("status") in {"new", "not_contacted"})
        with_phone = sum(1 for x in items if x.get("phone_e164"))
        with_website = sum(1 for x in items if x.get("website_url"))
        without_website = total - with_website
        with_email = sum(1 for x in items if x.get("primary_email"))
        with_social = sum(1 for x in items if x.get("social_links"))
        ratings = [float(x["rating"]) for x in items if x.get("rating") is not None]
        avg_rating = round(sum(ratings) / len(ratings), 2) if ratings else 0.0
        avg_completeness = (
            round(sum(int(x["completeness_score"]) for x in items) / total, 1) if total else 0.0
        )

        by_category: dict[str, int] = {}
        by_city: dict[str, int] = {}
        by_status: dict[str, int] = {}
        for x in items:
            cat = x.get("primary_category") or "unknown"
            by_category[cat] = by_category.get(cat, 0) + 1
            city = x.get("city") or "Unknown"
            by_city[city] = by_city.get(city, 0) + 1
            st = x.get("status") or "new"
            by_status[st] = by_status.get(st, 0) + 1

        return {
            "total_leads": total,
            "new_leads": new_leads,
            "with_phone": with_phone,
            "with_website": with_website,
            "without_website": without_website,
            "with_email": with_email,
            "with_social": with_social,
            "average_rating": avg_rating,
            "average_completeness": avg_completeness,
            "by_category": [
                {"key": k, "count": v} for k, v in sorted(by_category.items(), key=lambda i: -i[1])
            ],
            "by_city": [{"city": k, "count": v} for k, v in sorted(by_city.items(), key=lambda i: -i[1])],
            "by_status": [{"status": k, "count": v} for k, v in by_status.items()],
            "recent_jobs": [j.model_dump() for j in self.search_jobs[:10]],
        }

    def create_project(self, name: str, description: str, color: str) -> dict[str, Any]:
        proj_id = f"proj-{uuid.uuid4().hex[:8]}"
        proj = {
            "id": proj_id,
            "name": name.strip(),
            "description": description.strip(),
            "color": color or "#4F46E5",
            "created_at": datetime.now(UTC).isoformat(),
        }
        self.projects.insert(0, proj)
        return {**proj, "leads_count": 0}

    def create_saved_config(self, payload: Any) -> dict[str, Any]:
        cfg_id = f"cfg-{uuid.uuid4().hex[:8]}"
        cfg = {
            "id": cfg_id,
            "name": payload.name.strip(),
            "provider": payload.provider,
            "category_key": payload.category_key,
            "keywords": payload.keywords.strip(),
            "field_tier": payload.field_tier.value,
            "areas": [a.model_dump() for a in payload.areas],
            "filters": payload.filters,
        }
        self.saved_configs.insert(0, cfg)
        return cfg


_STORE_SINGLETON = WorkspaceStore()


def get_workspace_store() -> WorkspaceStore:
    return _STORE_SINGLETON
