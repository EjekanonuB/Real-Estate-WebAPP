# Janora Real Estate

Janora is a five-page property marketplace for European home seekers and the agents, realtors and landlords who list homes. The MVP includes public search, property enquiries, image uploads and a private owner dashboard for publishing, editing and archiving listings.

## Run locally

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
uvicorn app.main:app --reload
```

Open [http://127.0.0.1:8000](http://127.0.0.1:8000). SQLite migrations run automatically in development and demo properties are seeded on an empty local database. Files in `index.html`, `discover.html`, `about.html`, `contact.html`, and `register.html` are served as five separate pages. The public CSS and JavaScript are served from explicit routes; the application does not expose the project root as a static directory.

## Marketplace features

- Discover available homes by city, property type and sale/rental status.
- Register or sign in as an agent, realtor or landlord.
- Upload JPEG, PNG or WebP listing photos (8 MB maximum).
- Create, edit and archive owned property listings.
- Send a consent-based enquiry about a published home.
- Switch between light and dark themes; use responsive navigation and the back-to-top control.

Accounts are password-hashed and authenticated with signed, HTTP-only, SameSite=Lax session cookies. Listing APIs verify ownership on update and archive operations. New listings publish immediately. Subscription billing, email verification, password reset and agent verification are not included in this MVP.

## PostgreSQL

Create a PostgreSQL database and least-privilege application role. Configure secrets and allowed hostnames before applying migrations:

```powershell
$env:DATABASE_URL = "postgresql+psycopg://janora_app:YOUR_PASSWORD@localhost:5432/janora"
$env:ALLOWED_HOSTS = "your-domain.eu,www.your-domain.eu"
$env:APP_ENV = "production"
$env:SESSION_SECRET = "a-long-cryptographically-random-secret"
$env:SESSION_COOKIE_SECURE = "true"
alembic upgrade head
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

PostgreSQL schema upgrades are explicit; apply Alembic migrations before deploying. For SQLite, migrations are applied automatically at app startup. Store credentials in a deployment secret manager, terminate HTTPS at a trusted proxy, keep PostgreSQL private, and use managed backups and point-in-time recovery. Run the application with a production ASGI process manager behind a reverse proxy.

## API

- `GET /api/health`
- `GET /api/properties` — filters: `city`, `property_type`, `status` (`sale`/`rent`), `max_price`.
- `GET /api/properties/{slug}`
- `POST /api/inquiries`
- `POST /api/accounts/register`, `POST /api/accounts/login`, `POST /api/accounts/logout`, `GET /api/accounts/me`
- `POST /api/my/media`
- `GET`, `POST /api/my/properties`; `PUT`, `DELETE /api/my/properties/{id}` (authenticated owner only).

## Before a public launch

- Replace the development social links with Janora’s verified profile URLs.
- Publish legal terms, controller identity, privacy notice and retention/deletion policy for the markets served.
- Add email verification, recovery flows, platform support/moderation and edge-level rate limits/bot protection.
- Configure a strong `SESSION_SECRET`, `SESSION_COOKIE_SECURE=true`, explicit `ALLOWED_HOSTS`, HTTPS and production database credentials.
- Use durable, access-controlled object storage/CDN for uploaded images and add backup/retention policies.
- No payment provider or subscription plan is configured; accounts and listing management are currently free.
