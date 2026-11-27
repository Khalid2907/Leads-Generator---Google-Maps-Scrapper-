# Development guide

Keep Next.js routing in `apps/web/src/app`. Put UI belonging to a section under components for that feature. Keep HTTP calls in `src/lib/api.ts` and wire types in `src/lib/types.ts`. Keep FastAPI handlers in `app/api/v1`, request and response models in `app/schemas`, provider HTTP logic under `app/providers` and framework-independent policies in `app/domain`. Run each package's checks from its package root. The historical design documents under `docs/` describe planned features.

## Optional local database and Redis

```bash
docker compose -f infra/docker-compose.yml --env-file .env.example up -d postgres redis
(cd apps/api && .venv/bin/alembic upgrade head)
(cd apps/api && .venv/bin/alembic current)
```

Use an API `.env` whose `DATABASE_URL` matches the local container password. The database uses PostgreSQL 16, PostGIS, `pg_trgm` and `citext`. Keep existing Compose database volumes when upgrading. Run schema changes with Alembic against the intended database after verifying the connection target. Optional `CHECK_INFRA_ON_HEALTH=true` checks connections and returns HTTP 503 when either service is unavailable.

To start the full local Docker stack, use `docker compose -f infra/docker-compose.yml --env-file .env.example --profile web up --build`. In this setup the web app runs on port 3000 and the API listens on port 8000. Apply schema with `docker compose -f infra/docker-compose.yml exec api alembic upgrade head` when working on the DB. All ports bind to loopback. Use a dedicated database for new migration tests.

## Fixtures and checks

The demo workspace and deterministic discovery provider seed synthetic data inside the process. Set `APP_MODE=demo` for the demo and restart to discard in-memory changes. Use the pytest suite for mocked Places requests, geospatial behavior, policy, CSV and independent XLSX reading, and staging gateway behavior. `npm run typecheck` and `npm run build` validate the frontend. There is currently no separate frontend test runner or lint configuration.

For controlled local Places tests, use a restricted server key and a small area plus a low cell limit. Treat results as provider content and keep them out of test fixtures. Validate the optional browser map separately with a referrer-restricted Maps JavaScript key.
