# MapLead — Advanced Business Lead Generation & Intelligence Platform

MapLead is a modular, multi-tenant lead intelligence platform that discovers businesses across geographic search areas through authorized providers (Google Places API (New), Overture Maps / Foursquare Open Source Places, and pluggable providers), normalizes and deduplicates records with per-field provenance, manages leads through a CRM pipeline, runs optional enrichment workflows, and exports policy-compliant spreadsheets and reports.

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for the complete system architecture, database schema, provider data-policy design, adaptive quadtree acquisition engine, API catalog, cost model, and 7-phase roadmap.

---

## Repository Structure

```
.
├── apps/
│   ├── api/                  # FastAPI backend, domain engine, providers, SQLAlchemy + Alembic
│   └── web/                  # Next.js (App Router) + TypeScript + Tailwind CSS v4 frontend
├── docs/
│   ├── ARCHITECTURE.md       # System architecture, schema, API catalog & roadmap
│   ├── api-contract-phase1.md
│   └── adr/                  # Architecture Decision Records (0001..0003)
├── infra/
│   └── docker-compose.yml    # PostgreSQL 16 + PostGIS 3.4, Redis 7, MinIO, API, worker, web
└── .env.example              # Environment template
```

---

## Quick Start (Local Development — No Docker Required for Phase 1)

### 1. Backend API (`apps/api` — port 8000)

```bash
cd "apps/api"
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"

# Run tests & linter
.venv/bin/pytest -q
.venv/bin/ruff check .

# Start API in demo mode (synthetic data, zero external calls)
APP_MODE=demo .venv/bin/uvicorn app.main:create_app --factory --reload --port 8000
```

### 2. Web Application (`apps/web` — port 3000)

```bash
cd "apps/web"
npm install
npm run dev -- --port 3000
```

Open `http://localhost:3000` (redirects to `/dashboard`, or go straight to `/discover` to plan multi-area adaptive quadtree searches).

---

## Running With Full Infrastructure (Docker Compose)

```bash
cp .env.example .env
docker compose -f infra/docker-compose.yml --env-file .env up --build
```

---

## Key Architectural Principles

1. **Provider Data Policy Enforcement ([ADR-0001](docs/adr/0001-provider-data-policy.md)):** Every provider declares field-level retention and exportability rules. Google Places content is treated according to Google Maps Platform Service Specific Terms (`place_id` retained indefinitely, coordinates cached ≤ 30 days, other content display-only and excluded from exports by default), whereas open/licensed providers (Overture Maps, Foursquare OS Places) and first-party website enrichment populate permanent, exportable fields.
2. **Adaptive Quadtree Acquisition ([ADR-0002](docs/adr/0002-adaptive-quadtree-acquisition.md)):** Overcomes the 60-result pagination cap per query by tiling search circles into latitude-corrected rectangular cells and recursively subdividing saturated cells down to 250 m, with pre-flight request & USD cost estimation.
3. **Demo Mode vs. Live Mode:** `APP_MODE=demo` registers a deterministic synthetic provider (`[DEMO]`-prefixed names, zero API cost). `APP_MODE=live` unregisters the demo provider completely and enforces real credentials.
