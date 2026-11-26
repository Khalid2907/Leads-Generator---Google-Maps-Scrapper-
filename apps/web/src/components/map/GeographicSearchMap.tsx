"use client";

import React, { useMemo, useState } from "react";
import {
  APIProvider,
  AdvancedMarker,
  Map as GoogleMap,
  Pin,
} from "@vis.gl/react-google-maps";
import {
  Compass,
  Grid,
  KeyRound,
  Layers,
  MapPin,
  Maximize2,
  Plus,
  ZoomIn,
  ZoomOut,
} from "lucide-react";
import type { LeadRecord, PlannedCell, SearchAreaInput } from "@/lib/types";

interface GeographicSearchMapProps {
  areas: SearchAreaInput[];
  activeAreaIndex: number;
  cells: PlannedCell[];
  leads: LeadRecord[];
  selectedLeadId?: string | null;
  onSelectLead?: (lead: LeadRecord) => void;
  onUpdateCenter?: (lat: number, lng: number) => void;
  heightClass?: string;
}

const ENV_BROWSER_KEY =
  process.env.NEXT_PUBLIC_GOOGLE_MAPS_BROWSER_KEY || "";
const ENV_MAP_ID =
  process.env.NEXT_PUBLIC_GOOGLE_MAPS_MAP_ID || "DEMO_MAP_ID";

export const EGYPT_PRESETS = [
  { label: "Central Cairo", lat: 30.0444, lng: 31.2357, radius_m: 10000 },
  { label: "Sheikh Zayed City", lat: 30.0385, lng: 30.9833, radius_m: 10000 },
  { label: "New Cairo (5th Settlement)", lat: 30.0074, lng: 31.4913, radius_m: 12000 },
  { label: "Alexandria Corniche", lat: 31.2001, lng: 29.9187, radius_m: 10000 },
  { label: "Maadi & Degla", lat: 29.9602, lng: 31.2569, radius_m: 5000 },
  { label: "Heliopolis", lat: 30.0866, lng: 31.3225, radius_m: 6000 },
];

export function GeographicSearchMap({
  areas,
  activeAreaIndex,
  cells,
  leads,
  selectedLeadId,
  onSelectLead,
  onUpdateCenter,
  heightClass = "h-[460px]",
}: GeographicSearchMapProps) {
  const [runtimeBrowserKey, setRuntimeBrowserKey] = useState(ENV_BROWSER_KEY);
  const [showKeyInput, setShowKeyInput] = useState(false);
  const [viewMode, setViewMode] = useState<"tactical" | "google">(
    ENV_BROWSER_KEY ? "google" : "tactical"
  );
  const [showQuadtree, setShowQuadtree] = useState(true);
  const [zoomScale, setZoomScale] = useState(1.0);

  const primaryArea = areas[activeAreaIndex] || areas[0] || {
    id: "default",
    type: "circle",
    center: { lat: 30.0444, lng: 31.2357 },
    radius_m: 10000,
    label: "Central Cairo",
  };

  // Compute viewport bounding box in degrees for the Tactical SVG Quadtree Map
  const viewport = useMemo(() => {
    const degSpanBase = Math.max(
      0.03,
      ((primaryArea.radius_m / 111_195) * 2.55) / zoomScale
    );
    const cosLat = Math.max(
      0.2,
      Math.cos((primaryArea.center.lat * Math.PI) / 180)
    );
    const latHalf = degSpanBase / 2;
    const lngHalf = degSpanBase / (2 * cosLat);
    return {
      south: primaryArea.center.lat - latHalf,
      north: primaryArea.center.lat + latHalf,
      west: primaryArea.center.lng - lngHalf,
      east: primaryArea.center.lng + lngHalf,
      cosLat,
    };
  }, [primaryArea, zoomScale]);

  const projectToSvg = (lat: number, lng: number) => {
    const x =
      ((lng - viewport.west) / (viewport.east - viewport.west)) * 800;
    const y =
      ((viewport.north - lat) / (viewport.north - viewport.south)) * 480;
    return { x, y };
  };

  const handleSvgClick = (e: React.MouseEvent<SVGSVGElement>) => {
    if (!onUpdateCenter) return;
    const rect = e.currentTarget.getBoundingClientRect();
    const relX = (e.clientX - rect.left) / rect.width;
    const relY = (e.clientY - rect.top) / rect.height;
    const clickedLng =
      viewport.west + relX * (viewport.east - viewport.west);
    const clickedLat =
      viewport.north - relY * (viewport.north - viewport.south);
    onUpdateCenter(
      Number(clickedLat.toFixed(5)),
      Number(clickedLng.toFixed(5))
    );
  };

  return (
    <div className="flex flex-col overflow-hidden rounded-xl border border-zinc-800 bg-zinc-950">
      {/* Map Header Controls */}
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-zinc-800/80 bg-zinc-900/70 px-3.5 py-2 text-xs">
        <div className="flex items-center gap-2">
          <span className="inline-flex items-center gap-1.5 font-medium text-zinc-200">
            <Compass className="h-3.5 w-3.5 text-indigo-400" />
            Spatial Intelligence Canvas
          </span>
          <span className="rounded bg-zinc-800 px-2 py-0.5 font-mono text-[11px] text-zinc-300 tabular-nums">
            {primaryArea.center.lat.toFixed(4)}°N,{" "}
            {primaryArea.center.lng.toFixed(4)}°E ·{" "}
            {(primaryArea.radius_m / 1000).toFixed(1)} km
          </span>
        </div>

        <div className="flex flex-wrap items-center gap-1.5">
          <button
            type="button"
            onClick={() => setShowQuadtree((v) => !v)}
            className={`inline-flex items-center gap-1 rounded-md border px-2 py-1 text-[11px] font-medium transition ${
              showQuadtree
                ? "border-indigo-500/50 bg-indigo-500/15 text-indigo-300"
                : "border-zinc-800 bg-zinc-900 text-zinc-400 hover:text-zinc-200"
            }`}
          >
            <Grid className="h-3 w-3" />
            Quadtree ({cells.length})
          </button>

          <button
            type="button"
            onClick={() =>
              setViewMode((m) => (m === "tactical" ? "google" : "tactical"))
            }
            className="inline-flex items-center gap-1 rounded-md border border-zinc-700 bg-zinc-800/80 px-2.5 py-1 text-[11px] font-medium text-zinc-200 transition hover:border-indigo-500/50"
          >
            <Layers className="h-3 w-3 text-indigo-400" />
            {viewMode === "google"
              ? "Google Maps JS View"
              : "Tactical Quadtree View"}
          </button>

          <button
            type="button"
            onClick={() => setShowKeyInput((s) => !s)}
            className="inline-flex items-center gap-1 rounded-md border border-zinc-800 bg-zinc-900 px-2 py-1 text-[11px] text-zinc-400 hover:border-zinc-700 hover:text-zinc-200"
            title="Configure Google Maps Browser Key or Demo Key"
          >
            <KeyRound className="h-3 w-3" />
            {runtimeBrowserKey ? "Maps Key Active" : "Set Maps Key"}
          </button>
        </div>
      </div>

      {/* Optional Browser Key Bar */}
      {showKeyInput && (
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-zinc-800 bg-zinc-900/95 px-3.5 py-2 text-xs">
          <div className="flex flex-1 items-center gap-2">
            <input
              type="password"
              value={runtimeBrowserKey}
              onChange={(e) => setRuntimeBrowserKey(e.target.value.trim())}
              placeholder="Paste NEXT_PUBLIC_GOOGLE_MAPS_BROWSER_KEY or Maps Demo Key..."
              className="w-full max-w-md rounded-md border border-zinc-700 bg-zinc-950 px-2.5 py-1 text-xs text-zinc-100 focus:border-indigo-500 focus:outline-none"
            />
            <button
              type="button"
              onClick={() => {
                if (runtimeBrowserKey) setViewMode("google");
                setShowKeyInput(false);
              }}
              className="rounded-md bg-indigo-600 px-2.5 py-1 text-xs font-medium text-white hover:bg-indigo-500"
            >
              Apply
            </button>
          </div>
          <a
            href="https://mapsplatform.google.com/maps-demo-key?utm_campaign=gmp_git_agentskills_v1"
            target="_blank"
            rel="noreferrer"
            className="text-[11px] text-indigo-400 underline hover:text-indigo-300"
          >
            Mint free Maps Demo Key →
          </a>
        </div>
      )}

      {/* Map Viewport (CF2: explicit height so map never collapses to 0x0) */}
      <div className={`relative w-full ${heightClass} bg-[#0b0d13]`}>
        {viewMode === "google" && runtimeBrowserKey ? (
          <APIProvider apiKey={runtimeBrowserKey}>
            <GoogleMap
              defaultCenter={primaryArea.center}
              center={primaryArea.center}
              defaultZoom={12}
              mapId={ENV_MAP_ID}
              internalUsageAttributionIds={["gmp_git_agentskills_v1"]}
              gestureHandling="greedy"
              disableDefaultUI={false}
              style={{ width: "100%", height: "100%" }}
              onClick={(ev) => {
                const ll = ev.detail?.latLng;
                if (ll && onUpdateCenter) {
                  onUpdateCenter(
                    Number(ll.lat.toFixed(5)),
                    Number(ll.lng.toFixed(5))
                  );
                }
              }}
            >
              {/* Search Area Center Markers */}
              {areas.map((area, idx) => (
                <AdvancedMarker
                  key={area.id || idx}
                  position={area.center}
                  title={`Search Center: ${area.label || `Area ${idx + 1}`}`}
                >
                  <Pin
                    background="#4F46E5"
                    borderColor="#E0E7FF"
                    glyphColor="#FFFFFF"
                  />
                </AdvancedMarker>
              ))}

              {/* Discovered Business AdvancedMarkers */}
              {leads
                .filter(
                  (l) => l.latitude !== null && l.longitude !== null
                )
                .map((lead) => (
                  <AdvancedMarker
                    key={lead.id}
                    position={{
                      lat: lead.latitude as number,
                      lng: lead.longitude as number,
                    }}
                    title={`${lead.name} (${lead.primary_category})`}
                    onClick={() => onSelectLead?.(lead)}
                  >
                    <Pin
                      background={
                        selectedLeadId === lead.id
                          ? "#10B981"
                          : lead.website_url
                            ? "#0EA5E9"
                            : "#F59E0B"
                      }
                      borderColor="#09090B"
                      glyphColor="#09090B"
                    />
                  </AdvancedMarker>
                ))}
            </GoogleMap>
          </APIProvider>
        ) : (
          /* Interactive Tactical Quadtree & Radius Vector Map */
          <svg
            viewBox="0 0 800 480"
            onClick={handleSvgClick}
            className="h-full w-full cursor-crosshair select-none"
            role="img"
            aria-label="Interactive geographic search area, adaptive quadtree grid, and discovered business locations"
          >
            <defs>
              <pattern
                id="geo-grid"
                width="40"
                height="40"
                patternUnits="userSpaceOnUse"
              >
                <path
                  d="M 40 0 L 0 0 0 40"
                  fill="none"
                  stroke="#181b26"
                  strokeWidth="1"
                />
              </pattern>
              <radialGradient id="area-glow" cx="50%" cy="50%" r="50%">
                <stop offset="0%" stopColor="#4F46E5" stopOpacity="0.22" />
                <stop offset="75%" stopColor="#4F46E5" stopOpacity="0.07" />
                <stop offset="100%" stopColor="#4F46E5" stopOpacity="0.0" />
              </radialGradient>
            </defs>

            <rect width="800" height="480" fill="url(#geo-grid)" />

            {/* Stylized Nile / Coastal Geography Reference Lines */}
            <path
              d="M 395 0 Q 410 140 388 250 T 405 480"
              fill="none"
              stroke="#1e293b"
              strokeWidth="14"
              strokeLinecap="round"
              opacity="0.55"
            />

            {/* Planned Quadtree Cells */}
            {showQuadtree &&
              cells.map((cell) => {
                const nw = projectToSvg(cell.bbox.north, cell.bbox.west);
                const se = projectToSvg(cell.bbox.south, cell.bbox.east);
                const w = Math.max(2, se.x - nw.x);
                const h = Math.max(2, se.y - nw.y);
                return (
                  <g key={cell.id}>
                    <rect
                      x={nw.x}
                      y={nw.y}
                      width={w}
                      height={h}
                      fill="rgba(79, 70, 229, 0.05)"
                      stroke="rgba(99, 102, 241, 0.32)"
                      strokeWidth="0.9"
                    />
                  </g>
                );
              })}

            {/* Search Areas (Circles) */}
            {areas.map((area, idx) => {
              const centerPt = projectToSvg(area.center.lat, area.center.lng);
              const edgePt = projectToSvg(
                area.center.lat + area.radius_m / 111_195,
                area.center.lng
              );
              const rPx = Math.max(12, Math.abs(centerPt.y - edgePt.y));
              const isActive = idx === activeAreaIndex;
              return (
                <g key={area.id || idx}>
                  <circle
                    cx={centerPt.x}
                    cy={centerPt.y}
                    r={rPx}
                    fill="url(#area-glow)"
                    stroke={isActive ? "#6366F1" : "#38BDF8"}
                    strokeWidth={isActive ? "2" : "1.5"}
                    strokeDasharray={isActive ? "none" : "6 4"}
                  />
                  {/* Center Crosshair */}
                  <circle
                    cx={centerPt.x}
                    cy={centerPt.y}
                    r="5"
                    fill="#4F46E5"
                    stroke="#E0E7FF"
                    strokeWidth="2"
                  />
                  <text
                    x={centerPt.x + 10}
                    y={centerPt.y + 4}
                    fill="#E0E7FF"
                    fontSize="11"
                    fontWeight="600"
                  >
                    {area.label || `Area #${idx + 1}`} (
                    {(area.radius_m / 1000).toFixed(1)} km)
                  </text>
                </g>
              );
            })}

            {/* Discovered Business Pins */}
            {leads
              .filter((l) => l.latitude !== null && l.longitude !== null)
              .map((lead) => {
                const pt = projectToSvg(
                  lead.latitude as number,
                  lead.longitude as number
                );
                const isSelected = selectedLeadId === lead.id;
                const fill = isSelected
                  ? "#10B981"
                  : lead.website_url
                    ? "#38BDF8"
                    : "#F59E0B";
                return (
                  <g
                    key={lead.id}
                    transform={`translate(${pt.x}, ${pt.y})`}
                    onClick={(ev) => {
                      ev.stopPropagation();
                      onSelectLead?.(lead);
                    }}
                    className="cursor-pointer"
                  >
                    {isSelected && (
                      <circle
                        r="13"
                        fill="none"
                        stroke="#10B981"
                        strokeWidth="2"
                      />
                    )}
                    <circle
                      r={isSelected ? "6.5" : "5"}
                      fill={fill}
                      stroke="#09090B"
                      strokeWidth="1.5"
                    />
                  </g>
                );
              })}
          </svg>
        )}

        {/* Floating Zoom & Legend Overlay */}
        <div className="pointer-events-none absolute inset-x-3 bottom-3 flex flex-wrap items-end justify-between gap-2">
          <div className="pointer-events-auto flex flex-wrap items-center gap-3 rounded-lg border border-zinc-800/90 bg-zinc-950/90 px-3 py-1.5 text-[11px] text-zinc-300 backdrop-blur">
            <span className="inline-flex items-center gap-1.5">
              <span className="h-2.5 w-2.5 rounded-full bg-indigo-500 ring-2 ring-indigo-300/40" />
              Search Center
            </span>
            <span className="inline-flex items-center gap-1.5">
              <span className="h-2.5 w-2.5 rounded-full bg-sky-400" />
              Has Website
            </span>
            <span className="inline-flex items-center gap-1.5">
              <span className="h-2.5 w-2.5 rounded-full bg-amber-400" />
              No Website (Opportunity)
            </span>
            <span className="inline-flex items-center gap-1.5 text-zinc-400">
              Click map to reposition search center
            </span>
          </div>

          {viewMode === "tactical" && (
            <div className="pointer-events-auto flex items-center gap-1 rounded-lg border border-zinc-800 bg-zinc-950/90 p-1 backdrop-blur">
              <button
                type="button"
                onClick={() =>
                  setZoomScale((z) => Math.min(3.5, Number((z * 1.25).toFixed(2))))
                }
                aria-label="Zoom in"
                className="rounded p-1 text-zinc-300 hover:bg-zinc-800"
              >
                <ZoomIn className="h-3.5 w-3.5" />
              </button>
              <button
                type="button"
                onClick={() => setZoomScale(1.0)}
                aria-label="Reset zoom"
                className="rounded px-1.5 py-0.5 font-mono text-[10px] text-zinc-400 hover:bg-zinc-800"
              >
                {Math.round(zoomScale * 100)}%
              </button>
              <button
                type="button"
                onClick={() =>
                  setZoomScale((z) => Math.max(0.4, Number((z / 1.25).toFixed(2))))
                }
                aria-label="Zoom out"
                className="rounded p-1 text-zinc-300 hover:bg-zinc-800"
              >
                <ZoomOut className="h-3.5 w-3.5" />
              </button>
            </div>
          )}
        </div>
      </div>

      {/* Quick Location Presets Footer */}
      <div className="flex flex-wrap items-center gap-1.5 border-t border-zinc-800/80 bg-zinc-900/40 px-3.5 py-2 text-[11px]">
        <span className="mr-1 inline-flex items-center gap-1 text-zinc-400">
          <MapPin className="h-3 w-3 text-indigo-400" />
          Quick Regions:
        </span>
        {EGYPT_PRESETS.map((preset) => (
          <button
            key={preset.label}
            type="button"
            onClick={() => onUpdateCenter?.(preset.lat, preset.lng)}
            className="rounded-md border border-zinc-800 bg-zinc-900 px-2 py-0.5 text-zinc-300 transition hover:border-indigo-500/40 hover:text-white"
          >
            {preset.label}
          </button>
        ))}
      </div>
    </div>
  );
}
