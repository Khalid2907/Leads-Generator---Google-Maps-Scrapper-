# API v1

Run the API locally to use `/docs` and `/openapi.json`. Endpoints use the `/api/v1` prefix.

| Area | Methods and paths |
| --- | --- |
| System | GET `/health`, `/meta` |
| Catalog | GET `/providers`, `/categories` |
| Search | POST `/search/plan`, `/search-jobs/estimate` (compatibility alias), `/search/execute` |
| CRM | GET `/leads`, GET/PATCH `/leads/{lead_id}`, POST `/leads/{lead_id}/notes`, POST `/leads/bulk` |
| Workspace | GET/POST `/projects`, POST `/search-configs`, POST `/enrichment/run`, GET `/analytics/overview`, GET `/team` |
| Export | POST `/exports/download`, POST `/exports/generate`, GET `/exports/history` |

Leads enter through discovery and can be removed through the bulk action. List queries support filtering, sort direction and pagination. `/exports/download` sends an attachment with its MIME type, export ID and row count. `/exports/generate` supports CSV and JSON text previews. Provider-restricted fields are omitted from exports. Validation errors use an `error` envelope and responses carry an `X-Request-ID` for support. The staging proxy forwards these response headers and denies cross-origin writes.
