# MAPLEAD repository audit

This records the pre-refactor baseline. The working tree was clean. The repository already separated the Next.js and FastAPI applications under `apps/`.

| Area | Baseline |
| --- | --- |
| Web | Next.js 15 App Router, React 19, TypeScript, Tailwind 4, Lucide, Google Maps JS via vis.gl. Root and ten predefined section pages use a shared client-side platform component. CSS and the map fallback live in source; there is no tracked public asset directory. |
| API | FastAPI with Pydantic schemas and settings, Uvicorn, structured logging, domain geo/normalization/provider policy, and a single v1 router. |
| Data | A process-global in-memory workspace handles leads, projects, notes, search and export history, analytics and team fixtures. A separate SQLAlchemy async PostgreSQL/PostGIS model registry and Alembic initial migration define 29 tables. Interactive routes never open a database session. |
| Authentication | Argon2, JWT, tokens, role helpers and auth-related models exist. No login, session verification, authorization dependency or tenant isolation protects these routes. CORS is browser policy, so direct API callers can still read or change records and trigger billable discovery. |
| Routes | Health, metadata, provider/category catalogs, planning and discovery, lead list/detail/update/bulk/notes, projects and saved search configuration, enrichment, export download/generation/history, analytics and team. The implementation has no general-purpose lead create/delete endpoint. |
| Integrations | Google Places API (New) on the backend, optional Google Maps JS on the frontend, synthetic discovery/enrichment in demo. No external AI client or live website enrichment pipeline. |
| Jobs | Discovery runs inside the HTTP request, including provider calls and retries. Enrichment runs inline. Download rendering is offloaded to a thread while the request waits. Job IDs and summaries live in memory. No deployed queue consumer, job recovery or worker entry point exists. |
| Exports | Genuine XLSX (openpyxl), CSV and JSON generated in memory. The download route returns bytes; history keeps metadata only. No object storage calls or local output files are required for the download flow. |
| Delivery | Separate Dockerfiles, Compose for local infrastructure, Render blueprint for API, Vercel config for web, shell launcher. Compose's worker target points at a missing module. Render selects demo by default. The frontend proxy defaults to port 8088 while Compose API uses 8000. |
| Verification | 18 existing API tests pass on Python 3.14 with a TestClient deprecation warning. Ruff and web type checking pass. API mypy reports three missing openpyxl stub imports. Docker daemon access is sandbox-restricted from the initial probe. No tracked frontend test suite or ESLint configuration. |

## Maintenance findings

- A tracked-file SHA-256 inventory found no byte-identical duplicates. `domain/estimate.py` and `domain/estimation.py` implement near-identical estimators. The provider and domain category catalogs also overlap, but have different schemas. Repository searches found no consumers of the former estimator or provider catalog. Keep these modules until compatibility and the catalog differences can be reviewed.
- The root npm lockfile is empty and there is no root package manifest. Package operations run from `apps/web`, whose own lockfile is populated.
- `MapLeadPlatform.tsx` mixes section UI, request state and formatting. `WorkspaceStore` mixes seeding, discovery, CRM, analytics, enrichment and exports. The existing app split is appropriate. Establish API boundaries before attempting a store rewrite.
- A follow-up static import graph found no cycles among the current Python application modules or web source files.
- Naming diverges around estimate/estimation and the intentionally retained search estimate alias. No broken application import was found by the baseline checks. Compose's worker path is a broken deployment-only reference. Local virtual environments, npm installs and editor state are development artifacts and should remain outside version control.
- Redis was referenced in settings and infrastructure, but the API never executed a Redis command. ARQ was declared as a dependency without a worker. MinIO and S3 settings existed without application readers. Keep provisioned volumes intact when changing Compose. Health currently reports database and Redis as healthy on a flag alone.
- Environment examples include unused Sentry, Hunter, S3 and map-center values. Live startup permits a missing Places key and production validation only rejects one JWT placeholder pattern. Fixed ports and local fallback URLs are usable for development but can route deployments incorrectly.
- Authentication gaps, non-durable state, concurrent access to shared memory, request-bound discovery, Google content retention enforcement and the old Next.js version block release. Export code already neutralizes spreadsheet formulas and applies provider policy. Durable data access will need to preserve that policy and enforce retention before storing provider content.
- Existing migrations dynamically derive schema from live model metadata. Freeze migration definitions before introducing schema revisions. The initial downgrade drops tables and has no place in a production rollback procedure.

## Refactor plan

1. Preserve the monorepo, API URLs, response shapes, existing tests and migration history. Separate v1 endpoint groups and isolate the workspace dependency per application.
2. Make health checks truthful, validate deployment configuration, and align local and hosted startup. Keep the current in-memory implementation limited to development and explicitly protected evaluation.
3. Verify both builds and API behavior, then document hosting settings, production release gates and the remaining persistence, security and worker work.
