# Environment reference

Compose reads the root environment template. Local FastAPI loads `apps/api/.env` when run in its package directory. Next.js loads `apps/web/.env.local` and other framework environment files. Set hosted values in each platform's encrypted environment settings. Values prefixed with `NEXT_PUBLIC_` are built into client JavaScript. Set backend credentials only on their owning service.

| Variable | Consumer and visibility | Requirement and purpose |
| --- | --- | --- |
| `ENVIRONMENT` | API, server | Defaults to `development`. Render uses `staging`, which enables the gateway and disables API docs. `production` explicitly fails startup until release gates are implemented. |
| `APP_MODE` | API, server | Defaults to `demo`, required value for staging. `live` enables the Google provider and omits the demo discovery provider. |
| `STAGING_GATEWAY_TOKEN` | API and Next.js server, secret | Required for staging and Vercel builds. Use identical randomly generated values of at least 32 characters. |
| `BACKEND_INTERNAL_URL` | Next.js server | Required HTTPS API origin in Vercel. Locally defaults to `http://127.0.0.1:8088`. Point Compose web at `http://api:8000`. |
| `NEXT_PUBLIC_API_URL` | Web, public | Optional direct API origin. Leave blank for the same-origin proxy and staging. |
| `NEXT_PUBLIC_GOOGLE_MAPS_BROWSER_KEY` | Web, public | Optional Maps JavaScript API key with referrer and API restrictions. Without it, the built-in map canvas is available. |
| `NEXT_PUBLIC_GOOGLE_MAPS_MAP_ID` | Web, public | Optional Google map ID. Defaults to `DEMO_MAP_ID`. |
| `GOOGLE_PLACES_SERVER_KEY` | API, secret | Required to execute Google discovery. Unset in staging. Restrict to Places API (New) and the API's approved egress where possible. |
| `GOOGLE_PLACES_BASE_URL` | API, server | Optional provider origin plus version path, defaults to Google's v1 service. Use test doubles for provider tests. |
| `GOOGLE_PLACES_TIMEOUT_S` | API, server | Optional request timeout, defaults to 15 seconds. |
| `GOOGLE_PLACES_RPS` | API, server | Reserved settings field. The current provider registry does not wire it into request throttling. |
| `DATABASE_URL` | API tooling and probe, secret | Required for configured Alembic commands and database probes. Use a `postgresql+asyncpg://` URI. Percent-encode credentials. Production connections require TLS. Local settings contain a development fallback. |
| `REDIS_URL` | API probe, secret if credentialed | Optional. Used when infrastructure probes are enabled. Default is `redis://localhost:6379/0`. |
| `POSTGRES_PASSWORD` | Compose, secret | Development container password. Match it to the API DSN. The template value is for local use. |
| `CHECK_INFRA_ON_HEALTH` | API, server | Optional, defaults false. When true, probes PostgreSQL and Redis and returns 503 if either fails. |
| `CORS_ORIGINS` | API, server | Optional comma-separated exact origins for direct browser access. Leave empty for staging. Localhost origins are allowed by the development middleware. |
| `HOST`, `PORT` | API, server | Host setting is reserved. The Docker command listens on all container interfaces and uses injected `PORT` or 8000. Local CLI binds to loopback explicitly. |
| `LOG_LEVEL`, `LOG_JSON` | API, server | Optional logging controls. Defaults to INFO and text. Render sets JSON logging. |
| `APP_NAME`, `APP_VERSION` | API, public via metadata | Optional API identification. |
| `JWT_SECRET_KEY`, `JWT_ALGORITHM`, `ACCESS_TOKEN_EXPIRE_MINUTES`, `REFRESH_TOKEN_EXPIRE_DAYS` | API, secret key and server settings | JWT helper configuration for future session integration. The app's staging gateway uses a separate secret. Initialize a unique signing secret when adding user authentication. |
| `DEFAULT_COUNTRY_REGION` | API, public via workspace metadata | Optional default workspace region, `EG`. |
| `MIN_CELL_M`, `MAX_PLANNED_CELLS` | API, server | Optional subdivision and plan limits. Defaults 250 m and 2,500 cells. |
| `MAX_RADIUS_M`, `MAX_AREAS_PER_SEARCH` | API, public via metadata | Advertised limits, defaults 50,000 m and ten areas. Validation also has schema and geometry limits. |
| `MIN_RADIUS_M`, `MAX_INITIAL_CELL_M` | API, server | Reserved setting fields. Request and geometry validation currently use code defaults for these constraints. |
| `VERCEL` | Vercel system environment | Signals hosted build validation. Keep Vercel's automatic system environment variable exposure enabled. |

S3, Sentry, Hunter and web map-center entries from earlier templates had no application readers. The staging stack has no cloud export storage or AI service.
