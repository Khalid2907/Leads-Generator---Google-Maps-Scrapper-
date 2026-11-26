# Phase 1 API contract (backend ⇄ web)

Base URL: `${NEXT_PUBLIC_API_URL}` (default `http://localhost:8000`). All JSON. Errors:
`{"error": {"code": "string", "message": "human readable", "details": {...} | null}}` with a proper HTTP status.
CORS: the API allows the origins listed in `CORS_ORIGINS` (default `http://localhost:3000`).

## GET /api/v1/health
`200 {"status": "ok", "version": "0.1.0", "mode": "demo" | "live", "checks": {"database": "ok|unavailable|skipped", "redis": "ok|unavailable|skipped"}}`

## GET /api/v1/meta
```json
{
  "app_name": "MapLead",
  "version": "0.1.0",
  "mode": "demo",
  "discovery_providers": ["demo"],
  "default_provider": "demo",
  "limits": { "max_radius_m": 50000, "max_areas_per_search": 10, "min_cell_m": 250 }
}
```

## GET /api/v1/providers
```json
{
  "items": [
    {
      "key": "google_places",
      "name": "Google Places API (New)",
      "kind": "discovery",
      "enabled": true,
      "configured": false,
      "status_message": "GOOGLE_PLACES_SERVER_KEY is not set",
      "capabilities": {
        "max_results_per_query": 60,
        "page_size": 20,
        "max_pages": 3,
        "supports_rectangle_restriction": true,
        "supports_type_filter": true,
        "field_tiers": [
          { "key": "pro", "label": "Pro — name, address, location, category, status, Maps URL", "cost_per_1000_usd": 32.0, "free_monthly_requests": 5000, "fields": ["name", "address", "..."] },
          { "key": "enterprise", "label": "Enterprise — adds phone, website, rating, reviews, hours, price", "cost_per_1000_usd": 35.0, "free_monthly_requests": 1000, "fields": ["..."] },
          { "key": "enterprise_atmosphere", "label": "Enterprise + Atmosphere — adds editorial summary & attributes", "cost_per_1000_usd": 40.0, "free_monthly_requests": 1000, "fields": ["..."] }
        ]
      },
      "policy": {
        "attribution": "Google Maps",
        "summary": "Only the Place ID may be stored indefinitely. Coordinates may be cached for up to 30 days. Other content is display-only, refreshed on demand, and excluded from exports.",
        "field_groups": [
          { "group": "identifier", "retention": "indefinite", "ttl_days": null, "exportable": true },
          { "group": "geo", "retention": "ttl", "ttl_days": 30, "exportable": false },
          { "group": "content", "retention": "transient", "ttl_days": null, "exportable": false }
        ]
      }
    }
  ]
}
```
`enabled` = registered in this mode (demo provider is enabled only in demo mode; in live mode it is absent).
`configured` = credentials present.

## GET /api/v1/categories
```json
{
  "items": [
    { "key": "dentist", "label": "Dentists", "group": "Healthcare", "keywords": ["dentist"], "provider_types": { "google_places": "dentist" } },
    { "key": "dermatologist", "label": "Dermatologists", "group": "Healthcare", "keywords": ["dermatologist"], "provider_types": { "google_places": "doctor" } }
  ],
  "groups": ["Healthcare", "Food & Drink", "..."]
}
```

## POST /api/v1/search/plan  (pure computation — no provider calls, no side effects)
Request:
```json
{
  "provider": "google_places",
  "category_key": "dentist",
  "keywords": "pediatric dentist",
  "field_tier": "enterprise",
  "areas": [ { "type": "circle", "center": { "lat": 30.0, "lng": 31.0 }, "radius_m": 10000, "label": "optional" } ],
  "initial_cell_m": null
}
```
Validation: at least one of `category_key` / `keywords`; 1–10 areas; `radius_m` 100–50000; lat −90..90, lng −180..180;
`field_tier` must exist for the provider; `initial_cell_m` optional 250–10000 (auto when null).

Response `200`:
```json
{
  "provider": "google_places",
  "field_tier": "enterprise",
  "initial_cell_m": 2000,
  "cells": [ { "id": "a0-r3-c4", "area_index": 0, "depth": 0, "bbox": { "south": 29.9, "west": 30.9, "north": 29.92, "east": 30.92 } } ],
  "cells_count": 81,
  "area_km2": 314.16,
  "estimate": {
    "requests": { "min": 81, "expected": 140, "max": 420 },
    "cost_usd": { "min": 2.84, "expected": 4.90, "max": 14.70 },
    "cost_per_1000_usd": 35.0,
    "free_monthly_requests": 1000,
    "currency": "USD",
    "assumptions": ["Each cell needs at least 1 request; dense cells need up to 3 pages and may be split into 4 sub-cells.", "Prices are list prices before free monthly usage; verify on the official pricing sheet."]
  },
  "coverage_notes": ["Google returns at most 60 results per query; dense cells are subdivided automatically down to 250 m.", "Results depend on provider coverage — not every business is listed."],
  "warnings": []
}
```
For the `demo` provider, costs are 0 and a note says the data is synthetic.
