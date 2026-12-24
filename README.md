# Christmasly

Personalised Christmas greetings with share links. One FastAPI service serves the pages, API and admin.

## Run locally (Python 3.10+)

    python3 -m venv venv && . venv/bin/activate      # Windows: venv\Scripts\activate
    pip install -r requirements.txt
    cp .env.example .env    # set PUBLIC_URL=http://localhost:8000, TRUST_PROXY=0, ADMIN_PASSWORD
    uvicorn --factory app.main:create_app --port 8000

Site: http://localhost:8000 · Admin: http://localhost:8000/admin/

## Deploy (Ubuntu VPS + your domain)

1. Point the domain's DNS A record at the server.
2. `sudo apt install python3-venv caddy`, copy this folder to `/opt/christmasly`, create the venv as above.
3. Fill in `/opt/christmasly/.env` (real `https://` PUBLIC_URL, SECRET_KEY, ADMIN_PASSWORD, TRUST_PROXY=1). `chmod 600 .env`, and make the folder owned by `www-data`.
4. `/etc/systemd/system/christmasly.service`:

        [Unit]
        Description=Christmasly
        After=network.target
        [Service]
        User=www-data
        WorkingDirectory=/opt/christmasly
        ExecStart=/opt/christmasly/venv/bin/uvicorn --factory app.main:create_app --host 127.0.0.1 --port 8000
        Restart=always
        [Install]
        WantedBy=multi-user.target

5. `/etc/caddy/Caddyfile` (HTTPS is automatic):

        your-domain.example {
            reverse_proxy 127.0.0.1:8000
        }

6. `sudo systemctl enable --now christmasly && sudo systemctl reload caddy`

Run **one** worker: rate limits are held in memory. A separate Cloudflare Pages frontend is not needed; put Cloudflare
in front of the domain if you want CDN caching and country statistics (the country header is only trustworthy then).
Back up `christmasly.db` (`sqlite3 christmasly.db ".backup backup.db"`) or use `pg_dump`.

## Monetisation: read before switching it on

Checked on 24 December 2026 against ShrinkMe's [API page](https://shrinkme.io/developers),
[terms](https://shrinkme.io/pages/terms) (effective 12 Nov 2026) and [rates](https://shrinkme.io/payout-rates).

- **Visitors see a human check and advertising pages before the destination.** So the direct link is always the main
  share option; the ad-supported link is a separate, labelled extra. It is off by default.
- Forbidden: auto-redirects, "click to unlock", bots, asking people to click your links to earn, hiding the ad pages.
- The terms neither name nor exclude greeting platforms. Ask ShrinkMe support for written confirmation that links
  shared by your users are acceptable. They can withhold earnings for traffic they judge invalid.
- Account holder must be 18+. Payout minimum is US$5 for most methods (UPI, PayPal and others listed).
- Published rate for India: US$4.50 per 1,000 paid views (22 Dec), one paid view per visitor per day. Rates change.
  Only people who use the ad link and finish its pages count.
- The API creates links only. It cannot report views or earnings, so type those into the admin panel.
- Other providers were not reviewed. To add one, subclass `ShortlinkProvider` in `app/shortlinks.py`.

## Admin

Dashboard, CSV export, search and delete greetings, reports, theme on/off, expiry, provider switch, AdSense IDs
(one labelled block on the homepage only), audit log, encrypted ShrinkMe key, CSV and JSON export.
Free hosting: see [DEPLOY_RENDER_NEON.md](DEPLOY_RENDER_NEON.md).
AdSense needs Google's approval; it may also need extra CSP hosts and a consent banner. Untested.

## API

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/themes` | Active themes |
| POST | `/api/greetings` | Create. JSON: `theme_id` (required), `sender_name`, `recipient_name`, `message`, `customisation` |
| GET | `/api/greetings/{id}` | Read one |
| POST | `/api/greetings/{id}/shortlink` | Retry ad link: `{"manage_token"}` from create |
| POST | `/api/events/{id}/{share\|cta\|open}` | Count an action |
| POST | `/api/reports` | `{"greeting": link or id, "reason"}` |

`customisation`: `font, size (0.75-1.35), color, background (#rrggbb), align, position, decorations, effects[],
envelope, fade, music, reduced_motion`. Errors are `{"error": "..."}`.

## Database

`themes, greetings, shortlinks, analytics, reports, settings, audit_log, schema_version`. Migrations are the list in
`app/db.py`; reference DDL is in `migrations/schema.sql`. There is no users table because there are no accounts.
Themes are data in `app/themes.py`; after editing, restart and run `python tools/render_og.py`.

## Testing report (24 December 2026)

- `pytest tests`: 25 passed. Create (full and empty), invalid input, XSS, private link previews, cross-site and rate
  limits, shortlink success / failure / retry (**provider mocked**), expiry, admin access, report, delete, themes, CSV.
- `tools/browser_check.py` in Chromium at 360px and 1366px: homepage, theme preview, studio, create, image download,
  recipient opening the link, create-your-own button. No console errors, no sideways scroll.
- PostgreSQL 16: create, Malayalam text, report, admin and export worked.
- **Not tested:** a real ShrinkMe account, a real WhatsApp share and preview, iPhone Safari, real low-end phones,
  audible music quality, AdSense, the deployment steps above. Treat it as ready for a trial launch after you check these.

## Security checklist

- [x] Server-side validation, length limits, unknown fields rejected
- [x] Output escaping and a strict Content-Security-Policy
- [x] Random 10-character IDs; no user-supplied redirect targets
- [x] Admin: password from environment, signed HttpOnly SameSite cookie, CSRF tokens, login throttling, audit log
- [x] Origin check on writes, rate limits, honeypot
- [x] API key encrypted or in the environment, server-side only and kept out of logs and pages
- [x] No raw IP addresses in the database (your web server's own logs may keep them)
- [ ] Set strong SECRET_KEY and ADMIN_PASSWORD, keep the OS updated, schedule backups
- [ ] Have the privacy policy and terms reviewed for your situation

## Differences from the brief

Artwork is original drawn illustration, not photography. Previews and downloads use JPEG/PNG. No automatic word
filter: moderation is by reports. Deleting a greeting erases its text and keeps an anonymous row for counts.
Fonts are SIL OFL (licences in `static/fonts`); the music is a short tune generated in the browser.
