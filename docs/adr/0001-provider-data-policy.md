# ADR 0001 — Provider Data Policy governs storage, display and export

- **Status:** Accepted
- **Date:** 2026-11-26

## Context
MapLead discovers businesses through third-party data providers. Providers license their content differently:

- **Google Places API (New)** — under the Google Maps Platform Terms and Service Specific Terms, only the
  `place_id` may be stored indefinitely; latitude/longitude may be cached for up to 30 consecutive days; other
  Places content may not be cached, bulk-downloaded or used outside the service, and must be attributed when
  displayed (and displayed on a Google map when shown on a map).
- **Open datasets** (Overture Maps Places — CDLA-Permissive-2.0, Foursquare OS Places — Apache-2.0) allow storage
  and redistribution with attribution.

A lead-generation product whose core output is a persistent, exportable spreadsheet must therefore not treat all
provider content the same way.

## Decision
1. Every provider declares a `ProviderDataPolicy` in code: for each **field group** (`identifier`, `geo`,
   `content`, `contact`, `reputation`) it defines `retention` (`indefinite` | `ttl` | `transient`), `ttl_days`,
   `exportable`, and the attribution string.
2. All writes of provider content compute `content_expires_at` / `geo_expires_at` from the policy.
3. A scheduled purge job nulls expired provider fields and marks them `restricted` in `field_status`;
   **user-owned CRM data (status, notes, tags, activities, custom fields) is never purged by provider policy.**
4. The export service removes non-exportable fields and reports them in `export_jobs.excluded_fields`.
5. The UI displays the provider attribution wherever provider content is shown.

## Consequences
- Google Places is positioned as a live discovery/verification provider; persistent exportable leads come from
  providers whose license permits it (or from enrichment of the business's own public website).
- Policies are code-reviewed; changing one requires legal review. This ADR is not legal advice — the operator must
  review provider terms for their jurisdiction and use case.
