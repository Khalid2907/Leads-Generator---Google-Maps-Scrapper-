# Current architecture

```mermaid
flowchart LR
    Browser -->|HTTPS and Vercel Authentication in staging| Web[Next.js]
    Web -->|Same-origin API proxy and staging gateway token| API[FastAPI on Uvicorn]
    API --> Workspace[Application-scoped workspace memory]
    API --> Provider[Demo or Google Places discovery provider]
    API --> Export[In-memory XLSX, CSV and JSON renderer]
    Browser -. Optional Maps JavaScript .-> Maps[Google Maps]
    Alembic --> Postgres[PostgreSQL with PostGIS]
    API -. Optional connectivity probes .-> Postgres
    API -. Optional connectivity probes .-> Redis
```

The App Router renders the root and ten section routes. The client in `apps/web/src/lib/api.ts` defaults to same-origin `/api/v1` and supports a direct API origin for local or independent installations. In staging, Vercel authenticates the visitor before Next.js forwards the request. The proxy adds a server-only gateway token and forwards API responses including export headers. FastAPI compares the token in constant time. Staging uses a single synthetic workspace shared by authorized staging visitors. The API's local login/session and tenant boundary are future work. JWT, Argon2 and RBAC utilities are reusable building blocks.

The API router composes system/catalog, search, leads, workspace and export modules. Services coordinate discovery and workspace updates. Domain modules own geospatial calculations, normalization and provider data policy. The provider registry distinguishes the synthetic demo provider from Google Places discovery. Google browser maps and the backend Places integration use separate credentials.

SQLAlchemy models and the initial Alembic revision define tables for users, workspaces, projects, businesses, leads, jobs, exports and audit records. Current interactive handlers use `WorkspaceStore`. Its in-memory state disappears on restart and diverges across replicas. Model metadata is registered via `app.models`. The SQLAlchemy async engine helper enables pool pre-ping for future repository code.

Discovery runs in the request coroutine, with provider retries and a completed summary. Enrichment uses synthetic fixtures and skips real leads. Export downloads collect a snapshot, render it on a thread, then update history on the API event loop. The caller still waits for the file. A durable worker should claim persisted units of work, resume safely after interruption, and report progress from stored job state. The existing PostgreSQL job and cell models are the starting point. Introduce a separate persistent worker process once a claim/retry protocol and idempotent write path exist. Analyze load before adding a Redis dispatcher. The [historical architecture proposal](../ARCHITECTURE.md) and [ADRs](../adr/) describe the original design intent.

User-facing CRM mutations need an authenticated actor, workspace membership and scoped repository queries. Before making provider content durable, implement per-field storage and expiry rules and verify the allowed use against Google Places terms. Export files currently require no persistent storage and are returned directly. For queued or reusable downloads, store authorized artifacts in private object storage, keep expiration metadata, and issue short-lived download URLs after a workspace authorization check. [Google Places API policies](https://developers.google.com/maps/documentation/places/web-service/policies)
