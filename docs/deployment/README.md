# Vercel and Render deployment

The deployable target is a protected staging evaluation using synthetic data. Use a single Render API instance and restrict the Vercel project to invited testers. API state is process-local and resets on restart. Public production remains blocked. Hosting accounts, provisioning and DNS changes are operator steps.

## Deploy protected staging

1. Push the reviewed changes to a private GitHub repository. Enable GitHub Actions and require the MAPLEAD checks before merging. Keep local environment files and credentials out of the repository.
2. In Render, create a Blueprint from the repository using the root `render.yaml`. Generate a random token with `openssl rand -hex 32`. Enter it as `STAGING_GATEWAY_TOKEN` and store it in a secret manager. The blueprint sets `ENVIRONMENT=staging`, `APP_MODE=demo`, JSON logs and `/api/v1/health`. Leave the Places server key unset. Keep `CHECK_INFRA_ON_HEALTH=false`. Staging uses one API instance and needs no managed database, Redis or worker. Record the HTTPS API origin without a path. [Render Docker deployment](https://render.com/docs/docker) · [Render health checks](https://render.com/docs/health-checks)
3. Import the repository into Vercel. Set Root Directory to `apps/web`, Framework Preset to Next.js and Node.js to 22.x. Leave install, build and output overrides at their framework defaults. Vercel detects `package-lock.json` and uses `npm install`. The package build script runs `next build`, and the effective output is `.next`. The Node.js route handler proxies `/api/v1/*`; static assets and the App Router use normal Next.js handling. [Vercel monorepo configuration](https://vercel.com/docs/monorepos) · [Vercel package managers](https://vercel.com/docs/package-managers)
4. Enable Vercel Authentication and choose **All Deployments** in the project's Deployment Protection settings before serving the app. Disable protection exceptions and share access only with authorized testers. Apply protection to generated URLs and any staging domain. Set `BACKEND_INTERNAL_URL` to the Render HTTPS origin and `STAGING_GATEWAY_TOKEN` to the same secret for the Vercel environments to be deployed. Leave `NEXT_PUBLIC_API_URL` unset. If Vercel triggers an initial build during project import, add the two required values after protection is enabled, then redeploy. [Vercel protect-all announcement](https://vercel.com/changelog/protect-production-deployments-for-free-on-every-plan)
5. Optionally add a dedicated staging subdomain in Vercel Domains and create the DNS records that Vercel provides. Verify TLS and Deployment Protection on that hostname. If you enable Google Maps JavaScript, restrict the browser key to approved referrers and to Maps JavaScript API.
6. From a signed-out browser confirm the staging web page and web proxy are protected. Calling `<api-origin>/api/v1/health` directly should return 200. Calling `<api-origin>/api/v1/meta` directly without the token should return 401. Sign in to Vercel, check all ten sections, run demo discovery, filter and change one lead, download a CSV and XLSX, and confirm the map and export metadata. Record the deployment SHA and smoke results.

The browser uses same-origin API calls, so the staging backend uses an empty `CORS_ORIGINS` list. Local direct calls can use exact allowed origins. For a future direct production API, use explicit HTTPS origins with application authentication. A CORS allowlist only controls browser cross-origin requests.

## Troubleshooting

| Symptom | Check |
| --- | --- |
| Vercel build rejects environment | Set the HTTPS backend origin and gateway secret. Leave the browser API URL blank. |
| Site redirects to Vercel authentication | Sign in as an invited user and verify protection scope. |
| Proxy returns 401 | Compare the protected variables on both services. Redeploy after changes. A direct request to Render without the token is expected to receive 401. |
| Proxy returns 403 on writes | Open the site using its configured hostname and send API requests from that same browser origin. |
| Proxy returns 502 | Verify Render startup, TLS, and the backend origin. Check API and Vercel logs. |
| Health returns 503 | Check the optional database and Redis probes. Staging should skip these probes. |
| Search or export hits a hosted limit | Capture the request ID and size or elapsed time. Hosted function limits apply to the staging proxy. For production bulk jobs, use a persistent worker and private object storage. [Vercel function limits](https://vercel.com/docs/functions/limitations) |
| Map shows the built-in canvas | Verify the browser key and map ID or keep using the fallback. |

## Production release sequence

1. Add tenant-scoped data repositories and user authentication, then enforce permissions and rate limits. Review Google data retention and expiry before introducing durable provider records. Remove synthetic defaults from the live workspace path.
2. Provision a private managed PostgreSQL database with PostGIS, `pg_trgm` and `citext`. Use a TLS DSN, separate migration and runtime roles, and a least-privileged runtime role. Verify the existing revision and schema with `alembic current`. Back up any existing database and test restoration to a separate database before applying migrations.
3. Run `alembic upgrade head` once from the API image as a controlled deployment step against the target database. For Render, a pre-deploy command is available on eligible services. Future runtime repositories should share a bounded async pool per API process and dispose it on shutdown. Budget database connections across API and worker processes. Use provider-managed point-in-time recovery and keep a tested restore procedure. Roll back app deployments using compatible schema revisions and forward database repairs. [Render deployment steps](https://render.com/docs/deploys)
4. Deploy a separate persistent worker after the job lifecycle, job limits, retry, idempotency and progress API exist. Verify persistence across restarts and concurrent requests. Use private object storage for queued or retained export files, with scoped download authorization and expiry.
5. Verify a staging-like environment using isolated accounts and authorized provider credentials. Run live discovery, lead authorization and persistence tests, job interruption and replay, backups and restore tests, and large export tests. Replace the current production startup gate only after those checks pass, then attach the public domains and repeat the production smoke checks.

Vercel hosts the web app. A long-lived API service and persistent worker make sense once jobs, durable state and independent scaling exist. The API's current process-local workspace and request-bound discovery would behave inconsistently under Vercel Functions.
