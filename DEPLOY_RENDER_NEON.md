# Deploy Christmasly on Render Free with Neon Free

This guide prepares the existing Christmasly FastAPI app for a Render Free Web Service and a Neon Free PostgreSQL database. It does not deploy the app or create accounts. The service keeps the existing routes, themes, editor, greeting experience, admin dashboard, reporting, and optional ShrinkMe integration.

## Free-plan behavior and limits

Render documents Free web services as suitable for testing and hobby projects, not production applications. A Free service sleeps after 15 minutes without inbound traffic. It usually takes about a minute to wake on the next request. The service filesystem is temporary: local SQLite files and other writes disappear when the service restarts, sleeps, or redeploys. Render Free provides 750 instance hours per workspace per calendar month; services can be suspended after that allowance is used.

Neon's Free plan currently includes 100 compute-unit hours per project per month, 1 GB PostgreSQL storage per project, and 5 GB public network transfer per project. The database compute suspends after inactivity. Free-plan limits, service maintenance, and available recovery options can change. Keep the Neon project on Free and do not upgrade it if you must avoid paid services.

Render lists 5 GB of monthly outbound bandwidth for a Hobby workspace. If it is exceeded, Render may bill a workspace with a payment method attached; without a payment method it suspends services for the rest of the month. Pipeline-minute overages can also be billed when a payment method is attached unless a spending limit applies. To avoid charges, do not add a payment method, monitor usage, and accept that reaching a limit can make the website unavailable until the allowance resets. Custom domains, if purchased, are a separate cost; use the provided `onrender.com` URL for a no-purchase setup.

## What is persisted

All product records are stored in Neon PostgreSQL: greetings, reports, settings, theme state, analytics, shortlink records, audit logs, and migration version. Static images, fonts, templates, and JavaScript are part of the deployed source. The app rejects a production configuration that lacks a PostgreSQL `DATABASE_URL`, so it cannot quietly store production records in a local SQLite file.

The Render service's filesystem is not used for important records. The encrypted ShrinkMe key is stored in PostgreSQL, while `SHRINKME_ENCRYPTION_KEY`, the admin password, and the app signing key are server-side Render environment variables. Preserve the encryption key when redeploying: rotating it without re-encrypting the saved provider token makes that token unreadable.

The admin dashboard offers JSON and CSV exports. Download exports and store them somewhere outside Render and Neon. The JSON export excludes the ShrinkMe token and encrypted credential fields, so it is a data export, not a full credential backup. Neon Free has limited recovery history; do not treat the Free plan as a production backup service.

## Prerequisites

- A Git repository containing this project, pushed to a Git provider supported by Render.
- Free accounts at [Render](https://render.com/) and [Neon](https://neon.tech/).
- Python 3.10 or newer for local migration/test commands.

## 1. Create the Neon Free database

1. In Neon, create a project and keep it on the **Free** plan.
2. Open the project's **Connect** dialog and copy its PostgreSQL connection string. Use the pooled connection string for the running web app; it normally has `-pooler` in the hostname. Keep the TLS query parameters such as `sslmode=require` and `channel_binding=require` intact.
3. Treat the entire string as a password. Do not commit it, put it in a template, or send it in chat.
4. For a manual schema migration, Neon recommends the direct (non-pooler) connection string. The app's regular startup migration is compatible with the pooled service connection.

The connection string should look like this, with your actual values entered only in the provider dashboard or local shell environment:

```text
postgresql://USER:PASSWORD@HOST/DBNAME?sslmode=require&channel_binding=require
```

The app rewrites `postgresql://` and legacy `postgres://` URLs to SQLAlchemy's `postgresql+psycopg://` driver form. This uses the psycopg 3 dependency already included in `requirements.txt`.

## 2. Push the project to Git

Commit the project files, including `render.yaml`, `requirements.txt`, `app/`, `static/`, `templates/`, `migrations/`, and `tools/migrate.py`. Do not commit `.env`, provider connection strings, admin passwords, or any ShrinkMe token. The existing `.gitignore` excludes local environment files and databases.

## 3. Create the Render Free Web Service

1. In the Render dashboard, select **New → Blueprint** and connect the repository containing `render.yaml`.
2. Render should detect a single Python web service named `christmasly` with `plan: free`. Review the Blueprint before applying it. It defines no Render Postgres database or paid service.
3. When prompted for unsynced variables, provide:
   - `DATABASE_URL`: Neon **pooled** PostgreSQL URL.
   - `ADMIN_PASSWORD`: a long, unique password.
   - `SHRINKME_ENCRYPTION_KEY`: a Fernet key generated in the next section.
4. `SECRET_KEY` is generated by the Blueprint. Keep it stable; rotating it invalidates signed admin sessions and greeting-management tokens.
5. Confirm the Render service is on the **Free** plan. Do not add a payment method if you want to avoid Render usage overages. Be aware this means Render can suspend the service if a free allowance is exhausted.

The Blueprint uses:

- Build command: `pip install -r requirements.txt`
- Start command: `uvicorn --factory app.main:create_app --host 0.0.0.0 --port $PORT --proxy-headers --forwarded-allow-ips=*`
- Health path: `/_christmasly/health`
- `APP_ENV=production`, which requires PostgreSQL.

Do not use SQLite in Render. The web service's filesystem is ephemeral.

## 4. Generate the ShrinkMe encryption key

Generate a Fernet key locally using the project's installed dependency:

```sh
python3 -c 'from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())'
```

Paste the result into Render's protected `SHRINKME_ENCRYPTION_KEY` environment-variable input. Do not paste it into source code, chat, browser storage, or the Neon database. Keep a secure copy in your password manager. This key is required for dashboard-saved ShrinkMe credentials, even while monetization remains off.

The actual ShrinkMe API token is not required for deployment. Leave ShrinkMe disabled. Later, sign into `/admin/` and use the dashboard's ShrinkMe section to add, test, enable, disable, replace, or remove a token. A provider test creates a short link to `https://example.com/`; it does not visit that link. Direct greeting links remain available if ShrinkMe is off or fails.

## 5. Run migrations

The app automatically runs its versioned migration and seeds/refreshes all 12 theme definitions during startup before serving requests. The health check should pass only after the FastAPI app has initialized.

For a manual migration from a trusted machine, install the dependencies and set `DATABASE_URL` to Neon’s **direct, non-pooler** URL in the local process environment. Then run:

```sh
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
export APP_ENV=production
export DATABASE_URL='postgresql://USER:PASSWORD@DIRECT_HOST/DBNAME?sslmode=require&channel_binding=require'
python -m tools.migrate
```

Use your actual direct connection string in your shell; do not save it in Git. The command uses the same `db.migrate()` function as the app and refuses to run if `DATABASE_URL` is not PostgreSQL. It creates the schema and seeds theme definitions. It does not import records from a SQLite database. If an existing SQLite database contains records that must be retained, stop and plan a separate data migration before switching databases.

You normally do not need to run this command separately because the Render app performs the migration on first startup and after new migration versions are added.

## 6. Set the public URL and verify deployment

After Render allocates the service URL, open the service's **Environment** settings and set `PUBLIC_URL` to its exact HTTPS origin, for example `https://christmasly-xxxx.onrender.com` (use the URL Render actually provides). This makes share links and QR codes use the deployed hostname consistently. Save the value and let Render redeploy. Do not include a trailing slash or a path.

When the deployment finishes, verify all of these in a browser:

1. Open `https://YOUR-SERVICE.onrender.com/_christmasly/health`; expect `{"ok":true}`. The first request after sleeping may take about a minute.
2. Open `/` and confirm the homepage renders.
3. Open `/create`, confirm the editor loads, and confirm all 12 themes are listed.
4. Create a greeting, open its returned `/g/...` link, and load its `/qr.png` image. Confirm the QR encodes the Render HTTPS domain.
5. Open `/admin/`; confirm it asks for a password. Confirm unauthenticated dashboard/export requests are denied, then sign in with the configured password.
6. In the dashboard, submit a test report or change a setting only if you intend to create test production data. Remove test records afterward if desired.
7. Restart or redeploy the Render service and confirm a deliberately created test greeting still loads. This verifies data is coming from Neon rather than the Render filesystem.
8. Confirm ShrinkMe is disabled unless you intentionally added a real provider token and enabled it.

Do not report a production test as passed until the live URL has actually been opened and checked. This guide and local tests do not themselves publish the site.

## Environment variables

| Variable | Required | Purpose |
|---|---:|---|
| `APP_ENV` | Yes | Set to `production`; prevents SQLite use in production. |
| `DATABASE_URL` | Yes | Neon pooled PostgreSQL URL for the app. Keep it server-side. |
| `SECRET_KEY` | Yes | Signing key for admin sessions and greeting management tokens. Generated by the Render Blueprint. |
| `ADMIN_PASSWORD` | Yes | Password for `/admin/`; store only in Render environment settings. |
| `SHRINKME_ENCRYPTION_KEY` | Yes for dashboard-managed key | Stable Fernet key used to encrypt the ShrinkMe API key before database storage. |
| `TRUST_PROXY` | Yes | Set to `1` behind Render's proxy for client address/security behavior. |
| `PUBLIC_URL` | Recommended | Exact HTTPS origin from Render, used to construct canonical greeting/share/QR URLs. |
| `SHRINKME_API_KEY` | No | Legacy server-side fallback only. Prefer the authenticated admin settings. |
| `CREATE_LIMIT_PER_HOUR` | No | Optional public greeting creation limit; default is 30. |
| `CONTACT_EMAIL` | No | Optional contact address. |

## Limits and operational notes

- Render Free can sleep, restart, or be suspended. Availability is not guaranteed, and first-request cold starts are expected.
- Neon Free has fixed storage, compute, and data-transfer allowances. Monitor the Neon console and keep the plan Free.
- Render has bandwidth and build-pipeline allowances. Avoid attaching a payment method to reduce the risk of automatic overage billing; service availability can stop when free allowances run out.
- This app's abuse rate limiter is in memory and resets when the web service restarts. Product data and admin settings are in PostgreSQL and persist across app restarts while the Neon database remains available.
- The application automatically migrates schema on startup. Do not deploy breaking schema changes without first testing them against a separate Neon development branch/project.
- Download admin data exports periodically and store them separately. The export deliberately excludes credentials.
- The Render Free service has limited CPU and memory. Keep the single worker and do not add background jobs or resource-heavy tasks.

## Official references

- [Render Free services and their limitations](https://render.com/docs/free)
- [Render FastAPI deployment](https://render.com/docs/deploy-fastapi)
- [Render Blueprint specification](https://render.com/docs/blueprint-spec)
- [Render outbound bandwidth](https://render.com/docs/outbound-bandwidth)
- [Neon Free plan limits](https://neon.com/docs/introduction/plans)
- [Neon connection pooling](https://neon.com/docs/connect/connection-pooling)
