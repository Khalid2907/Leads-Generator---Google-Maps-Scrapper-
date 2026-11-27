# Delivery report

| Readiness | Scope |
| --- | --- |
| **Ready** | Local demo. Versioned API route refactor, Next.js production build, Compose configuration, local staging gateway and frontend-to-backend smoke checks. |
| **Needs configuration** | Protected staging deployment on Render and Vercel, gateway secret, Vercel Authentication, DNS if needed and hosted smoke verification. Live Places and browser map verification also require explicitly scoped credentials. |
| **Blocked** | Public production. Interactive data is process-local and has no authenticated workspace boundary, durable jobs, or production usage limits. Starting with `ENVIRONMENT=production` fails explicitly. |
| **Not implemented** | Live website enrichment, AI analysis or personalized message generation, durable worker execution, progress/retry recovery, and durable export artifact storage. |

## Original and updated architecture

The project already had two applications under `apps/`. A single FastAPI router and a module-level in-memory singleton served the interactive workspace. Next.js forwarded API requests through a rewrite. PostgreSQL/PostGIS was represented by ORM models and Alembic, while Compose advertised unconnected MinIO and an unavailable ARQ worker.

The two application roots remain in place. Endpoint definitions were moved to `system.py`, `search.py`, `leads.py`, `workspace.py` and `exports.py` in `apps/api/app/api/v1`, with dependencies in `dependencies.py`. `router.py` composes them at the existing prefix. Analytics, team and settings JSX were extracted to separate components in `apps/web/src/components/platform`. Workspace fixtures moved to `apps/api/app/services/demo_workspace.py`. A single app-scoped workspace and coordinated seed initialization keep demo state consistent within one process. Exports render a snapshot without updating shared state from the export thread.

## Files and dependencies

- **Removed** · The empty root npm lockfile had no matching manifest or repository consumers. The web lockfile remains the package lock. Removed unused sample settings and the dormant MinIO and broken worker service entries in Compose. There were no application source-file deletions or database changes.
- **Added** · Split endpoint and UI files, workspace fixtures, health probes, staging proxy, Docker build exclusions, CI workflow, regression coverage and the audit, architecture, API, development and deployment guides.
- **Dependencies** · Updated Next.js to 15.5.29 and React/React DOM to 19.3.1. Used a scoped Next.js PostCSS override at 8.5.33 to clear the dependency advisories found in the first audit. Removed ARQ after verifying it had no runtime users and the configured worker module was missing. Added development-only openpyxl type stubs.
- **Security and configuration** · Added staging gateway token verification, same-origin restrictions on proxy writes, server-only token forwarding, and a production startup gate. Staging accepts synthetic mode only and rejects a Google Places server key. Provider export policy applies even when callers send the legacy override flag. Docker excludes local env files. Development servers bind to loopback where launched by the provided development scripts. Health probes execute real checks when enabled, with timeouts and failure status. Alembic consumes the DSN directly so percent-encoded credentials are supported.
- **Deployment** · Render uses the Docker API, platform port and health route. Vercel uses the `apps/web` root, Next.js defaults, Node.js 22 and a protected same-origin proxy. `vercel.json` keeps response headers. See the [deployment sequence](README.md) and [environment reference](environment.md). Staging requires `STAGING_GATEWAY_TOKEN` on both services and `BACKEND_INTERNAL_URL` on Vercel.

### Created files

| Area | Paths |
| --- | --- |
| API routing | `apps/api/app/api/v1/{dependencies,exports,leads,search,system,workspace}.py` |
| API services and tests | `apps/api/app/services/demo_workspace.py`, `apps/api/app/services/health.py`, `apps/api/tests/test_deployment.py` |
| Web | `apps/web/src/app/api/v1/[...path]/route.ts`, `apps/web/src/components/platform/{AnalyticsSection,SettingsSection,TeamSection}.tsx` |
| Build | `apps/api/.dockerignore`, `apps/web/.dockerignore`, `.github/workflows/checks.yml` |
| Documentation | `docs/architecture/{README,audit}.md`, `docs/deployment/{README,environment,delivery}.md`, `docs/development/README.md`, `docs/api/README.md` |

Compose now makes Alembic invocation explicit so starting the application never implicitly modifies an existing database. The initial revision and ORM table definitions remain in place.

## Verification

- All 23 Python tests passed on the local Python 3.14 environment, including mocked Google Places integration, export format and policy, the staging gateway and failure-side health probes. The existing Starlette TestClient deprecation warning remains.
- API Ruff and mypy, web TypeScript, npm clean install, npm dependency audit with zero reported advisories, Vercel-configured Next.js production build on Node.js 24, Compose configuration and Bash syntax passed.
- Local HTTP smoke with built Next.js and Uvicorn covered the root and all ten section routes and all 21 versioned operations. It exercised gateway enforcement, cross-origin write rejection, discovery, CRM changes and removal, sorting, filtering, and genuine CSV and XLSX responses.
- The Python 3.12 API image built and served the staging API on an injected port. Its health check and gateway behaved as expected. The Node.js 22 web image built with a clean install and successfully proxied requests to the API on an isolated Docker network.
- Alembic rendered the initial schema offline and applied it to a disposable PostgreSQL 16/PostGIS 3.4 database with a percent-encoded password. The API health endpoint confirmed connectivity to both the disposable database and Redis. Hosted verification, real Google calls, browser map rendering, and persistence through the interactive API remain open.

Use `bash run_local.sh` for the combined local setup. Run `npm ci && npm run build` from `apps/web` and `docker build -t maplead-api:local apps/api` from the repository root. The [deployment guide](README.md) gives the operator steps for staging and the gates for a future public release.
