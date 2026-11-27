# MapLead — Architecture, Risks & Roadmap (v1.0)

See the [current architecture](architecture/README.md) for implemented behavior. This document records the historical architecture proposal.

> Status: **Phase 1 foundation**. This document is the source of truth for the system design. A copy lives in the repo at `docs/ARCHITECTURE.md`.

---

## 1. Specification analysis

### 1.1 What the product really is
MapLead is a **multi-tenant lead-intelligence pipeline** with five independent subsystems:

1. **Acquisition** — turns *(category × geography)* into a complete-as-possible set of provider place records, under provider caps, quotas and cost budgets.
2. **Normalization & identity** — maps heterogeneous provider payloads into one internal business schema with per-field provenance, and deduplicates.
3. **Lead management (CRM layer)** — user-owned data: status, notes, tags, assignment, history.
4. **Enrichment** — optional, separately-billed jobs that add contacts (emails, socials, website data) with source + confidence + verification.
5. **Delivery** — filtering, analytics, exports.

The CRM layer must be stored **separately** from provider content, because provider content has licensing rules (retention, export) and CRM data does not.

### 1.2 Critical risks (ranked)

| # | Risk | Impact | Mitigation built into the design |
|---|------|--------|----------------------------------|
| **R1** | **Google Maps Platform terms restrict storing and exporting Places content.** Only `place_id` may be stored indefinitely; lat/lng may be cached ≤ 30 days; other content (name, phone, website, rating…) may not be cached/bulk-downloaded, and Places content shown without a Google map needs attribution. A permanent lead database + Excel export of Google-sourced phones/websites conflicts with these terms. | **Product-defining.** The headline use case ("export all doctors to Excel") cannot be legally served from Google content alone. | A **Provider Data Policy** engine: every provider declares per-field retention + exportability. Storage, display, refresh and export all go through it. Google content is held in an expiring snapshot layer, refreshed by `place_id` on demand, and is **excluded from exports by default**. The persistent, exportable lead DB is fed by **providers whose license permits storage/export** (see R2). *Have your counsel review the Google Maps Platform ToS + Service Specific Terms for your use case — this document is not legal advice.* |
| **R2** | Need a storable/exportable data source. | Core | Add **open/licensed POI providers**: **Overture Maps Places** (CDLA-Permissive-2.0) and **Foursquare OS Places** (Apache-2.0) — both include names, addresses, coordinates, categories and often phone/website/socials/emails, and allow storage & redistribution with attribution. Imported per region into PostGIS → zero per-query cost. Google remains the "freshness/coverage verification" provider. Commercial licensed APIs (e.g., HERE, TomTom, Foursquare Places API) can be added as providers. |
| R3 | Google result caps: Text Search max **60 results/query** (3 pages × 20), Nearby Search max **20**, no exhaustive listing. | Coverage | **Adaptive quadtree tiling** (see §4): rectangle-restricted Text Search per cell; saturated cells (60 hits) split into 4; cells still saturated at the minimum size are flagged so coverage is reported honestly. Never promise "all businesses". |
| R4 | Cost blow-ups in dense cities (tiling multiplies requests). | Money | Pre-flight **cost estimate**, per-job **budget cap** (max requests / max USD), field-tier selection (Pro vs Enterprise vs Atmosphere), usage ledger per request, workspace monthly cap. |
| R5 | Emails/socials are not in Google data. | Feature gap | Separate enrichment engine: crawl the business's own public website (robots.txt-respecting), plus pluggable licensed APIs (Hunter, etc.). Guessed emails are stored as `guessed`, never `verified`. |
| R6 | Privacy law: doctors/sole-proprietors are **natural persons** → personal data (Egypt PDPL No. 151/2020, GDPR if EU subjects, anti-spam rules). | Legal | Data retention controls, deletion, do-not-contact list, audit logs, lawful-basis note on exports, workspace data export/delete. |
| R7 | Category semantics: "dermatologist" is not a Google place type. | Quality | Category catalog maps UI categories → provider types + keywords (`includedType=doctor` + `textQuery="dermatologist"`). |
| R8 | Egypt-specific data: Arabic/English names, governorate = `administrative_area_level_1`, rare postal codes, `+20` phone formats. | Quality | Per-search `languageCode` (`ar`/`en`), E.164 normalization via `phonenumbers`, address-component parsing, RTL-ready UI. |
| R9 | Long-running jobs must survive restarts and show truthful progress. | Reliability | Durable cell queue in Postgres (`search_cells`), `FOR UPDATE SKIP LOCKED` claiming, idempotent upserts, progress derived from cell states and real counters, SSE stream. |
| R10 | Multi-tenant isolation bugs. | Security | Every tenant table carries `workspace_id`; all queries go through a workspace-scoped repository; RBAC dependency on every route; tests for cross-tenant access. |

### 1.3 Missing requirements (added to the backlog)
- **Billing & usage metering** (plans, credits, provider cost pass-through) — needed for a commercial SaaS.
- **Provider keys model**: platform key vs. Bring-Your-Own-Key per workspace (encrypted at rest).
- **i18n & RTL** (Arabic UI) — target market is Egypt.
- **Notifications** (email on invitation, job completed, export ready).
- **Do-not-contact / suppression list** and lawful-basis notes.
- **Data retention policy UI** (per-workspace purge, account deletion, DSAR export).
- **Super-admin console** (platform ops, abuse handling).
- **Public API / API tokens** for the future desktop client and integrations (CRM sync: HubSpot, Pipedrive).
- **Onboarding** (provider setup checklist, demo mode tour).
- **Polygon/drawn areas** (in addition to circles) — schema supports it from day one.

---

## 2. System architecture

```mermaid
flowchart LR
  subgraph Client
    WEB["Next.js web app"]
    DESK["Future desktop client (Tauri)"]
  end
  subgraph API["FastAPI (stateless)"]
    AUTH["Auth & RBAC"]
    REST["REST /api/v1"]
    SSE["SSE job events"]
    POL["Provider Data Policy"]
  end
  subgraph Workers["arq workers"]
    SJ["Search orchestrator"]
    EJ["Enrichment jobs"]
    XJ["Export builder"]
    PJ["Retention / purge cron"]
  end
  subgraph Providers["Provider layer (normalized)"]
    GP["Google Places API (New)"]
    OV["Overture / FSQ OS Places (PostGIS import)"]
    WE["Website crawler"]
    EM["Email API (e.g. Hunter)"]
  end
  PG[("PostgreSQL 16 + PostGIS")]
  RD[("Redis: queue, pub/sub, rate limits")]
  OS[("Object storage: exports")]
  WEB --> REST
  DESK --> REST
  WEB -. EventSource .-> SSE
  REST --> PG
  REST --> RD
  SSE --> RD
  RD --> Workers
  Workers --> PG
  Workers --> Providers
  Workers --> OS
  Workers -- progress --> RD
```

### 2.1 Stack decisions

| Layer | Choice | Why |
|---|---|---|
| Frontend | **Next.js (App Router) + TypeScript + Tailwind CSS v4** | SSR shell for fast first paint, mature ecosystem. |
| UI primitives | In-house component kit; native `<dialog>`/popover where possible; Radix only for complex a11y widgets | Consistent design system, few deps. |
| Data grid | **TanStack Table + TanStack Virtual** | Headless, virtualized, handles 10k+ rows, column resize/visibility. |
| Server state | **TanStack Query** | Caching, optimistic bulk updates, background refetch. |
| Map | **Google Maps JS via `@vis.gl/react-google-maps`** + Advanced Markers + MarkerClusterer | Required to display Google Places content on a Google map (ToS). Browser key is referrer-restricted and limited to Maps JS API — the **server** Places key is never shipped to the browser. |
| Backend | **Python 3.12 + FastAPI + Pydantic v2** | Async I/O for provider calls, strong validation, auto OpenAPI → generated TS types for web + desktop. |
| ORM / migrations | **SQLAlchemy 2.0 (async, asyncpg) + GeoAlchemy2 + Alembic** | Mature, typed, PostGIS support. |
| Jobs | **arq (Redis)** for dispatch; **Postgres is the durable job state** | Async-native; resumability doesn't depend on queue internals. |
| DB | **PostgreSQL 16 + PostGIS 3.4** | Geo queries (`ST_DWithin`), JSONB, full-text (`pg_trgm`) for fuzzy dedup/search. |
| Cache/coord | **Redis 7** | Queue, pub/sub for SSE, distributed token buckets. |
| Exports | **XlsxWriter**, stdlib `csv`/`json`, **ReportLab** for PDF; stored in S3-compatible storage (MinIO locally) behind signed, expiring URLs. |
| Observability | **structlog** JSON logs with request/job correlation IDs, **Sentry** (optional DSN), Prometheus metrics endpoint. |
| Auth | Own auth in FastAPI: **argon2id** passwords, short-lived JWT access token + rotating refresh token (DB-stored, revocable). Web uses **httpOnly secure cookies** (works with EventSource); desktop/API clients use `Authorization: Bearer`. CSRF: SameSite=Lax + double-submit token on mutating requests. OAuth (Google) in Phase 6. |
| Deploy | Docker images; Cloud Run (api, worker) + Cloud SQL Postgres (PostGIS) + Memorystore Redis + GCS — or any equivalent (Fly/Render + Neon/Supabase + Upstash + S3). |

### 2.2 Modes
- `APP_MODE=demo` — only the **Demo provider** is registered. It produces **synthetic, clearly-labelled** businesses (names prefixed `[DEMO]`, phone numbers in a reserved fake range, `source=demo`). A persistent banner is shown in the UI. No external calls, no cost.
- `APP_MODE=live` — Demo provider is **not registered** and cannot be invoked. Real providers only; startup fails fast if a selected provider lacks credentials.

---

## 3. Provider architecture

```python
class DiscoveryProvider(Protocol):
    key: str                                  # "google_places", "overture", "demo"
    capabilities: ProviderCapabilities        # max_results_per_query, supports_rectangle, supports_pagination, field tiers…
    policy: ProviderDataPolicy                # retention + exportability per field group
    async def search_area(self, req: AreaSearchRequest) -> AsyncIterator[ProviderPage]: ...
    async def get_details(self, external_id: str, tier: FieldTier) -> NormalizedBusiness | None: ...
    def estimate_cost(self, requests: int, tier: FieldTier) -> Money: ...

class EnrichmentProvider(Protocol):
    key: str                                  # "website_crawler", "hunter", "social_finder"
    supported_fields: set[EnrichmentField]    # email, social, website_meta, phone
    async def enrich(self, business: NormalizedBusiness) -> list[EnrichedField]: ...
```

- Providers return **`NormalizedBusiness`** (internal schema), never raw payloads to upstream code. Raw payloads are stored only if the provider policy allows (for debugging/reprocessing).
- **`ProviderDataPolicy`** (per provider, defined in code, reviewed legally):

| Field group | Google Places (default) | Overture / FSQ OS | Demo |
|---|---|---|---|
| External ID | store indefinitely, exportable | store, exportable | store |
| Coordinates | cache ≤ 30 days, not exportable | store, exportable | store |
| Content (name, address, phone, website, rating, hours…) | transient display only (TTL = request/session), refresh by place_id, **not exportable** | store, exportable with attribution | store |
| Attribution | "Google Maps" required on display | "© Overture Maps Foundation" / "Foursquare" | "Demo data" |

A nightly `purge_expired_provider_content` job nulls expired fields and flips their `field_status` to `restricted`, while **CRM data (status, notes, tags, history) is preserved** because it is user-owned.

- **Registry**: providers are registered from config at startup; the UI reads `/api/v1/providers` to show available providers, their capabilities, configured state and policy summary.

---

## 4. Acquisition engine — adaptive quadtree search

**Goal:** maximize recall for *(query × area)* under the 60-result cap, with bounded cost.

1. **Plan** — for each search area (circle or polygon), compute the bounding box, lay an initial grid of square cells (default side chosen from radius: e.g. 10 km radius → 2 km cells), drop cells not intersecting the area. Persist as `search_cells(depth=0, status=pending)`.
2. **Estimate** — `requests ≈ cells × pages_per_cell × saturation_factor`, priced per provider field tier, shown to the user **before** starting. User sets a budget cap.
3. **Execute** (worker, concurrent, token-bucket rate-limited per provider):
   - `POST places:searchText` with `textQuery` (keyword), `includedType` (+`strictTypeFiltering`), `locationRestriction.rectangle` = cell, `pageSize=20`, follow `nextPageToken` up to 3 pages.
   - **Saturated** (60 results) and side > `MIN_CELL_M` (≈250 m) → mark `subdivided`, insert 4 children (depth+1).
   - Saturated at min size → `done` with `saturated=true` → surfaced as a coverage warning.
4. **Filter** — keep places whose distance to the circle center ≤ radius (`haversine`), or inside polygon.
5. **Upsert** — dedupe by `(workspace_id, provider, external_id)`; link into `project_leads`; update counters; publish event.
6. **Resume** — a job is resumable from any state: pending/failed cells are simply re-claimed. Page tokens are not persisted across restarts (they are short-lived); a restarted cell re-runs from page 1 and dedup makes this idempotent.

**Retries:** 429/500/502/503/504/network → exponential backoff with full jitter (base 0.5 s, cap 30 s, 5 attempts, honours `Retry-After`). 400 → no retry, recorded. 401/403 (bad key, API disabled, billing) → **job fails fast** with an actionable message. Every request is written to `provider_requests` (status, latency, SKU, cost) → quota & cost analytics.

**Progress (truthful):** `cells_done / cells_total` where `cells_total` grows as cells subdivide — the UI shows *"Cells 34 / 52 (grows as dense areas are split) · 412 requests · 1,284 unique places · $4.31 est."* No fabricated percentages.

**Cross-provider dedup (Phase 3):** candidate pairs via `ST_DWithin(geom, 75 m)` + `similarity(name_normalized) > 0.6` (pg_trgm) or E.164 phone match → merge into one `business` with multiple `business_sources`.

---

## 5. Database schema (PostgreSQL + PostGIS)

All tenant tables have `workspace_id uuid not null` (FK, indexed) and `created_at/updated_at timestamptz`. Primary keys are UUIDv7-style (time-ordered) `uuid`.

```mermaid
erDiagram
  users ||--o{ workspace_members : has
  workspaces ||--o{ workspace_members : has
  workspaces ||--o{ invitations : has
  workspaces ||--o{ projects : owns
  projects ||--o{ search_jobs : runs
  search_configs ||--o{ search_jobs : templates
  search_jobs ||--o{ search_cells : splits
  search_jobs ||--o{ provider_requests : logs
  workspaces ||--o{ businesses : owns
  businesses ||--o{ business_sources : "provided by"
  businesses ||--o{ business_contacts : has
  businesses ||--|| leads : "managed as"
  projects ||--o{ project_leads : contains
  leads ||--o{ project_leads : in
  leads ||--o{ lead_notes : has
  leads ||--o{ lead_activities : has
  leads ||--o{ lead_tags : tagged
  tags ||--o{ lead_tags : used
  workspaces ||--o{ enrichment_jobs : runs
  workspaces ||--o{ export_jobs : runs
  workspaces ||--o{ export_templates : saves
  workspaces ||--o{ saved_views : saves
  workspaces ||--o{ audit_logs : records
```

### Identity & tenancy
- **users**: id, email (citext unique), password_hash, full_name, avatar_url, locale, timezone, is_active, email_verified_at, last_login_at.
- **workspaces**: id, name, slug (unique), plan, settings jsonb (default language/region, monthly budget cap), created_by.
- **workspace_members**: workspace_id, user_id, role enum(`owner,admin,manager,member,viewer`), unique(workspace_id,user_id).
- **invitations**: workspace_id, email, role, token_hash, invited_by, expires_at, accepted_at.
- **refresh_tokens**: user_id, token_hash, family_id, expires_at, revoked_at, user_agent, ip.
- **api_tokens** (desktop/integrations): workspace_id, user_id, name, token_hash, scopes[], last_used_at, revoked_at.
- **provider_credentials** (BYOK): workspace_id, provider, encrypted_secret (Fernet/KMS), label, created_by.

### Discovery
- **projects**: workspace_id, name, description, color, created_by, archived_at.
- **search_configs** (saved searches): workspace_id, name, provider, query jsonb `{category_key, keywords[], included_type, language, region}`, areas jsonb `[{type:"circle",center:{lat,lng},radius_m,label} | {type:"polygon",coordinates}]`, field_tier, filters jsonb (e.g. `only_without_website`), created_by.
- **search_jobs**: workspace_id, project_id, search_config_id?, provider, query jsonb, areas jsonb, field_tier, status enum(`queued,running,paused,completed,failed,cancelled`), budget_max_requests, budget_max_usd, counters (cells_total, cells_done, cells_failed, requests_made, results_raw, places_unique, places_new, places_in_area), est_cost_usd, actual_cost_usd, coverage jsonb (saturated cells, warnings), error, started_at, finished_at, created_by.
- **search_cells**: job_id, parent_id, depth, bbox geometry(Polygon,4326), status enum(`pending,running,done,subdivided,failed,skipped`), pages_fetched, results_count, saturated bool, attempts, last_error, claimed_at, finished_at. Index (job_id, status).
- **provider_requests** (usage ledger): workspace_id, job_id?, provider, endpoint, sku, http_status, latency_ms, results, cost_usd, error_code, created_at. (Partition by month later.)

### Business data (provider-sourced, policy-governed)
- **businesses**: workspace_id, name, name_normalized, primary_category, categories text[], description, address_full, street, city, state (governorate), country_code, postal_code, geom geography(Point,4326), phone_e164, phone_national, website_url, website_domain, google_maps_url, rating numeric(2,1), reviews_count int, price_level smallint, opening_hours jsonb, business_status enum(`operational,closed_temporarily,closed_permanently,unknown`), attributes jsonb, **field_status jsonb** (`{"phone": {"state":"available|unavailable|not_investigated|restricted|error","source":"google_places","checked_at":"…","expires_at":"…"}}`), completeness_score smallint, verification_status enum(`unverified,provider_reported,verified,invalid`), first_seen_at, last_refreshed_at. Indexes: GIST(geom), GIN(name_normalized gin_trgm_ops), (workspace_id, primary_category), (workspace_id, completeness_score), partial indexes for has_phone/has_website.
- **business_sources**: business_id, workspace_id, provider, external_id, raw jsonb (nullable; only if policy allows), fetched_at, content_expires_at, geo_expires_at, attribution. **unique(workspace_id, provider, external_id)**.
- **business_contacts** (enriched + provider contacts with provenance): business_id, workspace_id, type enum(`phone,email,website,facebook,instagram,linkedin,x,tiktok,youtube,whatsapp,other`), value, normalized_value, source (provider key / URL where found), discovered_at, verification_status enum(`unverified,provider_reported,found_on_website,verified,guessed,invalid`), confidence numeric(3,2), is_primary. unique(business_id,type,normalized_value).

### CRM layer (user-owned, never purged by provider policy)
- **leads**: workspace_id, business_id (unique), status enum(`new,not_contacted,contacted,interested,follow_up,converted,not_interested,invalid`), priority enum(`low,medium,high,urgent`), assignee_id?, follow_up_at, last_contacted_at, source (provider/job), custom_fields jsonb, created_by. Indexes on (workspace_id,status), (workspace_id,assignee_id), (workspace_id,follow_up_at).
- **project_leads**: project_id, lead_id, first_job_id, added_at — PK(project_id, lead_id).
- **tags** (workspace_id, name, color, unique) / **lead_tags** (lead_id, tag_id).
- **lead_notes**: lead_id, workspace_id, author_id, body, created_at, edited_at.
- **lead_activities** (contact history + system events): lead_id, workspace_id, actor_id, type (`call,email,meeting,whatsapp,status_change,assignment,note,enrichment,…`), payload jsonb, occurred_at.
- **custom_field_definitions**: workspace_id, key, label, type (`text,number,date,select,bool`), options jsonb.
- **suppression_list**: workspace_id, type (phone/email/domain), value, reason.

### Enrichment / Export / Views / Audit
- **enrichment_jobs**: workspace_id, provider_keys[], lead_selection jsonb (filter or ids), status, counters, cost, created_by. **enrichment_results**: job_id, business_id, provider, status, fields_found, error.
- **export_templates**: workspace_id, name, format, columns jsonb (ordered field keys + labels), options jsonb (sheet split by category/city, filters), created_by.
- **export_jobs**: workspace_id, template_id?, format enum(`xlsx,csv,json,pdf`), selection jsonb, status, row_count, excluded_fields jsonb (policy-removed), storage_key, file_size, expires_at, created_by.
- **saved_views**: workspace_id, owner_id, name, is_shared, entity (`leads`), filters jsonb, sort jsonb, columns jsonb (visibility, order, widths).
- **audit_logs**: workspace_id, actor_id, action (`lead.bulk_update`, `export.download`, `member.role_change`…), entity_type, entity_id, metadata jsonb, ip, user_agent, created_at. Append-only.

---

## 6. REST API (v1)

Base `/api/v1`. JSON, cursor/offset pagination `{items,total,page,page_size}`, errors `{error:{code,message,details}}`. All workspace routes are under `/workspaces/{wid}/…` and require membership; the role matrix is enforced per route.

| Area | Endpoints |
|---|---|
| System | `GET /health`, `GET /meta` (mode, version, enabled providers, map browser-key presence) |
| Auth | `POST /auth/register`, `POST /auth/login`, `POST /auth/refresh`, `POST /auth/logout`, `POST /auth/password/forgot`, `POST /auth/password/reset`, `GET/PATCH /me` |
| Workspaces & team | `GET/POST /workspaces`, `GET/PATCH/DELETE /workspaces/{wid}`, `GET /workspaces/{wid}/members`, `PATCH/DELETE …/members/{uid}`, `POST …/invitations`, `GET …/invitations`, `DELETE …/invitations/{id}`, `POST /invitations/{token}/accept` |
| Catalog | `GET /providers` (capabilities, policy, configured), `GET /categories` (UI categories → provider mappings), `GET /geocode?q=` (server-side proxy), `GET /places/autocomplete?q=` |
| Projects | `GET/POST …/projects`, `GET/PATCH/DELETE …/projects/{id}`, `GET …/projects/{id}/stats` |
| Search configs | `GET/POST …/search-configs`, `GET/PATCH/DELETE …/search-configs/{id}` |
| Search jobs | `POST …/search-jobs/estimate` (no side effects), `POST …/search-jobs`, `GET …/search-jobs`, `GET …/search-jobs/{id}`, `POST …/search-jobs/{id}/pause\|resume\|cancel`, `GET …/search-jobs/{id}/cells`, `GET …/search-jobs/{id}/errors`, `GET …/search-jobs/{id}/events` (**SSE**) |
| Leads | `GET …/leads` (filters: `q,status[],category[],project_id,tag[],assignee_id[],has_phone,has_website,has_email,has_social,rating_min/max,reviews_min/max,business_status[],completeness_min,discovered_from/to,near=lat,lng,r`; `sort=field:dir`), `GET …/leads/map` (lightweight geo points), `GET/PATCH/DELETE …/leads/{id}`, `POST …/leads/bulk` (`{ids \| filter, action: update_status\|assign\|add_tags\|remove_tags\|delete\|set_priority, payload}`), `GET/POST …/leads/{id}/notes`, `GET/POST …/leads/{id}/activities`, `POST …/leads/{id}/refresh` (re-fetch provider content) |
| Tags / fields / views | `GET/POST/PATCH/DELETE …/tags`, `…/custom-fields`, `…/views` |
| Enrichment | `GET …/enrichment/providers`, `POST …/enrichment-jobs/estimate`, `POST/GET …/enrichment-jobs`, `GET …/enrichment-jobs/{id}`, `POST …/enrichment-jobs/{id}/cancel` |
| Exports | `GET/POST …/export-templates`, `POST …/exports` (`{format, template_id?, columns?, selection: all\|filter\|ids, preset: with_phone\|with_website\|without_website, split_by?}`), `GET …/exports`, `GET …/exports/{id}`, `GET …/exports/{id}/download` (short-lived signed URL, audited) |
| Analytics | `GET …/analytics/overview`, `…/analytics/leads-by-category`, `…/analytics/leads-by-area`, `…/analytics/status-distribution`, `…/analytics/completeness`, `…/analytics/search-performance`, `…/analytics/team` |
| Audit | `GET …/audit-logs` (owner/admin) |

**RBAC matrix (summary):** Viewer = read; Member = read + edit assigned/own leads, notes, run exports; Manager = + run searches/enrichment, bulk ops, assign; Admin = + members, providers, templates, settings; Owner = + billing, delete workspace, transfer ownership.

---

## 7. Folder structure

```
.
├── apps/
│   ├── api/                      # FastAPI + workers (Python 3.12)
│   │   ├── app/
│   │   │   ├── main.py           # app factory
│   │   │   ├── core/             # config, logging, security, errors, rate limiting
│   │   │   ├── db/               # engine/session, base model, mixins
│   │   │   ├── models/           # SQLAlchemy models (one module per bounded context)
│   │   │   ├── schemas/          # Pydantic request/response models
│   │   │   ├── api/v1/           # routers (thin) + deps (auth, workspace, rbac)
│   │   │   ├── services/         # use-cases (search orchestration, leads, exports…)
│   │   │   ├── domain/           # PURE logic: geo tiling, normalization, dedup, scoring, policy
│   │   │   ├── providers/        # discovery/ + enrichment/ + registry + base protocols
│   │   │   └── workers/          # arq settings + tasks
│   │   ├── migrations/           # Alembic
│   │   └── tests/
│   └── web/                      # Next.js app
│       └── src/
│           ├── app/              # routes: (auth), (app)/dashboard, discover, leads, projects, maps, enrichment, analytics, exports, team, settings
│           ├── components/ui/    # design-system primitives
│           ├── components/…      # feature components (discover, leads, map, layout)
│           ├── lib/              # api client, formatters, constants, hooks
│           └── styles/           # tokens
├── infra/                        # docker-compose, Dockerfiles, deploy notes
├── docs/                         # ARCHITECTURE.md, ADRs, runbooks
└── README.md
```

---

## 8. External services, credentials & estimated costs

> Prices are approximate public list prices (Google Maps Platform pay-as-you-go, post-March-2025 model). **Verify on the official [pricing sheet](https://cloud.google.com/maps-platform/pricing/sheet?utm_campaign=gmp_git_agentskills_v1)** before budgeting.

| Service | Credential | Used for | Approx. cost |
|---|---|---|---|
| **Places API (New)** — Text Search | Server API key (restricted to Places API (New), IP-restricted) | Discovery | Pro ≈ $32 / 1k req (5k free/mo) · Enterprise ≈ $35 / 1k (1k free/mo) · Ent.+Atmosphere ≈ $40 / 1k |
| Places API (New) — Place Details | same | Refresh one lead | Essentials ≈ $5 / 1k · Pro ≈ $17 / 1k · Enterprise ≈ $20 / 1k |
| Geocoding API | same | Address → coordinates | ≈ $5 / 1k (10k free/mo) |
| **Maps JavaScript API** | Browser key (HTTP-referrer restricted, Maps JS only) + Map ID | Interactive map | Dynamic Maps ≈ $7 / 1k loads (10k free/mo) |
| Overture Maps / FSQ OS Places | none (open data) | Storable/exportable POIs | $0 data; storage/compute only |
| Hunter.io (optional) | API key | Email discovery/verification | ≈ $34–49/mo starter tiers |
| Website crawler | none (self-hosted) | Emails/socials from official sites | compute only |
| Sentry (optional) | DSN | Error reporting | free tier |
| Hosting | cloud account | Run the platform | ≈ $60–200/mo at MVP scale (managed Postgres ~$25–80, Redis ~$10–30, 2 small containers, object storage ~$1) |

**Worked example** — "dentists within 10 km of Sheikh Zayed": ~314 km², initial 2 km grid ≈ 80 cells intersecting the circle; most suburban cells need 1 page, dense cells split → ~120–250 requests. At the Enterprise tier (phone/website/rating): **≈ $4–9 per run** (first 1,000 Enterprise requests/month free). A 15 km Cairo-wide "clinics" search may need 1,000–3,000 requests (**≈ $35–105**) — hence the mandatory estimate + budget cap.

**Credentials you'll need to provide:** `GOOGLE_PLACES_SERVER_KEY`, `NEXT_PUBLIC_GOOGLE_MAPS_BROWSER_KEY`, `NEXT_PUBLIC_GOOGLE_MAPS_MAP_ID` (or `DEMO_MAP_ID` for dev), optional `HUNTER_API_KEY`, `SENTRY_DSN`, S3/GCS credentials. For zero-cost prototyping, the **Maps Demo Key** works for Maps JS + Places (daily limits, non-production).

---

## 9. Implementation roadmap

| Phase | Scope | Exit criteria |
|---|---|---|
| **1 — Foundation** *(this delivery)* | Architecture, schema (all models + initial migration), provider interfaces + data-policy engine, Google Places & Demo providers, domain logic (tiling, normalization, scoring, dedup keys) with tests, `/health`, `/meta`, `/providers`, `/categories`, `/search-jobs/estimate`; Next.js app shell, design system, all 10 sections with empty/loading states, Discover page with map + radius + cell preview; docker-compose. | Tests green, web builds, estimate works end-to-end. |
| 2 — Core discovery | Auth + workspaces, search job lifecycle, arq worker with durable cells, rate limiter, SSE progress, live results table + map markers, geocode proxy, provider usage ledger. | Real search from UI with live progress (demo + Google). |
| 3 — Lead management | Leads API with full filter DSL, virtualized grid (resize/visibility/saved views), bulk actions, notes/activities/tags/custom fields, cross-provider dedup, Overture importer. | 50k leads browsable < 300 ms/page. |
| 4 — Enrichment | Website crawler (robots-aware), email/social extraction with provenance, Hunter provider, verification statuses, cost estimate. | Enriched fields show source/confidence. |
| 5 — Exports | XLSX (formatted, links, text phones, split sheets), CSV, JSON, PDF report, templates, policy-filtered columns, signed downloads. | Exports pass policy tests. |
| 6 — Analytics & teams | Dashboard + analytics endpoints, invitations, RBAC hardening, assignments, activity feed, team analytics, OAuth login. | RBAC test matrix green. |
| 7 — Production | Load tests, security review (OWASP ASVS L2 checklist), rate limiting, retention jobs, CI/CD, Sentry/metrics, deployment, docs. | Staging soak test, runbooks. |

---

## 10. Design system (initial)

- **Personality:** calm, dense, precise — Linear's restraint + Apollo's data density.
- **Typography:** Inter (variable) for UI, `tabular-nums` for all numeric columns; JetBrains Mono for IDs. Scale: 12 / 13 (table) / 14 (body) / 16 / 20 / 24 / 30.
- **Color tokens** (CSS variables, light + dark): neutral `zinc` surfaces; **primary indigo-600 `#4F46E5`**; success emerald, warning amber, danger rose, info sky. Lead status palette: New (slate), Not contacted (zinc), Contacted (sky), Interested (violet), Follow-up (amber), Converted (emerald), Not interested (rose), Invalid (neutral strike).
- **Spacing:** 4 px grid; radius 6 (controls) / 10 (cards) / 14 (dialogs); 1 px hairline borders over heavy shadows.
- **Density:** 36 px table rows (32 px compact), 32 px controls, sticky headers, keyboard navigation.
- **Layout:** collapsible left sidebar (icon rail on tablet, bottom tab bar + sheet on mobile), top bar with workspace switcher, global search (⌘K), job-status indicator.
- **States:** skeletons for every async region, actionable empty states, inline errors with retry, demo-mode banner.
- **Accessibility:** WCAG 2.2 AA contrast, visible focus rings, `prefers-reduced-motion`, semantic landmarks, RTL-ready logical CSS properties.
