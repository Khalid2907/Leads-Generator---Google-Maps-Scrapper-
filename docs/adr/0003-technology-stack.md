# ADR 0003 — Technology stack

- **Status:** Accepted
- **Date:** 2026-11-26

| Concern | Decision | Rationale |
|---|---|---|
| Web | Next.js (App Router), TypeScript, Tailwind CSS v4 | Fast SSR shell, strong ecosystem, matches team preference. |
| Grid | TanStack Table + TanStack Virtual | Headless, virtualized, resize/visibility built in. |
| Map | Google Maps JS via `@vis.gl/react-google-maps` | Google Places content must be shown on a Google map; the browser key is referrer-restricted, the server Places key never reaches the browser. |
| API | Python FastAPI + Pydantic v2 | Async I/O for provider calls; OpenAPI → generated TS client for web and a future Tauri desktop client. |
| ORM | SQLAlchemy 2 async + GeoAlchemy2 + Alembic | Mature, typed, PostGIS support. |
| Jobs | arq (Redis) for dispatch, Postgres for durable job state | Async-native; resumability is independent of queue internals. |
| Data | PostgreSQL 16 + PostGIS + pg_trgm, Redis 7 | Geo + fuzzy dedup in-DB; Redis for pub/sub, rate limits. |
| Auth | Own JWT (short access) + rotating refresh tokens; httpOnly cookies for web, Bearer for API/desktop | Works with SSE (EventSource), no vendor lock-in. |
| Exports | XlsxWriter, csv/json stdlib, ReportLab; S3-compatible storage with signed URLs | Fine-grained Excel formatting; secure download. |

Business logic lives in `apps/api/app/domain` and `services`, independent of HTTP and UI, so a desktop client can
reuse the same API.
