# MAPLEAD

MAPLEAD is a workspace for geographic business discovery and lead management. It plans area searches with adaptive quadtree cells, normalizes and deduplicates results, displays them on a map, and provides lead filtering, notes, bulk updates, projects, analytics and XLSX, CSV and JSON downloads.

The web app uses Next.js, React, TypeScript and Tailwind CSS. The API uses FastAPI, Pydantic and Uvicorn. Google Places API (New) powers live discovery, while optional Google Maps JavaScript renders the map. The schema uses SQLAlchemy and PostgreSQL/PostGIS with Alembic. The interactive workspace currently runs in memory and can seed a synthetic development demo.

## Local development

Use Python 3.12+ and Node.js 22 with npm. Docker Compose is optional for database and Redis development. From the repository root, `bash run_local.sh` starts both apps on ports 3001 and 8088. To set up the applications individually, use two terminals.

```bash
cd apps/api
cp -n .env.example .env
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[dev]'
uvicorn app.main:app --host 127.0.0.1 --port 8088 --reload
```

```bash
cd apps/web
cp -n .env.example .env.local
npm ci
npm run dev
```

Open `http://localhost:3000`. FastAPI's local API explorer is at `http://127.0.0.1:8088/docs`. The sample configuration needs no Google keys. The [environment reference](docs/deployment/environment.md) explains provider testing and hosting variables. The [developer guide](docs/development/README.md) covers Compose, infrastructure probes and database initialization.

## Checks and build

```bash
(cd apps/api && .venv/bin/pytest && .venv/bin/ruff check app tests migrations && .venv/bin/mypy app)
(cd apps/web && npm ci && npm run typecheck && npm run build)
docker build -t maplead-api:local apps/api
```

Discovery and exports run through the API process. The [architecture guide](docs/architecture/README.md) records the worker design and current execution model.

## Repository and hosting

| Path | Responsibility |
| --- | --- |
| `apps/web` | App Router pages, section and shared UI, API client, staging proxy, web lockfile |
| `apps/api` | API routes, providers, business logic, models, migrations and tests |
| `infra`, `render.yaml` | Local Compose and protected staging API blueprint |
| `.github/workflows/checks.yml` | CI checks for each application |
| `docs` | Audit, architecture, API, development, deployment and delivery report |

Protected staging uses Vercel for the web app and Render for FastAPI. Public production is blocked by workspace authentication, durable data access and background processing. See the [deployment guide](docs/deployment/README.md), [audit](docs/architecture/audit.md) and [delivery report](docs/deployment/delivery.md).
