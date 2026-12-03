# Janora Real Estate

Janora is a five-page property marketplace for Nigerian home seekers and the agents, realtors and landlords who list homes. The MVP includes public search, property enquiries, image uploads, verified accounts, subscription billing and moderated listings.

## Run locally

```powershell
Copy-Item .env.example .env
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
uvicorn app.main:app --reload
```

Configure SMTP settings in `.env` to receive verification and recovery emails, and set `ADMIN_EMAILS` to an address you control before registering the moderator account. Property listings default to Nigerian Naira (NGN); individual listings can use another supported currency. Configure Stripe keys and EUR recurring Price IDs to enable paid checkout; leave them empty to keep paid plans disabled. Open [http://127.0.0.1:8000](http://127.0.0.1:8000). SQLite migrations run automatically in development and demo properties are seeded on an empty local database. Files in `index.html`, `discover.html`, `about.html`, `contact.html`, and `register.html` are served as five separate pages. The public CSS and JavaScript are served from explicit routes; the application does not expose the project root as a static directory.

Run the focused billing, account-security, and moderation integration test with `python -m pip install -r requirements-dev.txt` followed by `python -m unittest discover -s tests`.

## Marketplace features

- Discover available homes by city, property type, sale/rental status, budget, bedroom count, keywords or property reference.
- Browse homes by property type, save searches on the current device, and compare up to three properties side by side.
- Save favourite properties in the current browser.
- Register or sign in as an agent, realtor or landlord after verifying their email.
- Upload JPEG, PNG or WebP listing photos (8 MB maximum).
- Create, edit and archive owned property listings; new and edited listings enter the moderation queue before becoming public.
- Send a consent-based enquiry about a published home.
- Request a password-reset link; verification and reset tokens are one-time-use and expire.
- Subscribe through Stripe Checkout and manage an existing subscription through the Stripe billing portal.
- Report published listings; allowlisted moderators can approve, reject or suspend listings and resolve reports.
- Switch between light and dark themes; use responsive navigation and the back-to-top control.

Passwords use Argon2 hashes. Sessions use signed, HTTP-only, SameSite=Lax cookies. Verification and recovery tokens are stored as SHA-256 digests. Account email is sent over configured SMTP with STARTTLS by default. Administrators are identified by their verified email address in `ADMIN_EMAILS`; do not use a normal user-controlled role field for moderation permissions.

### Plans and service configuration

| Plan | Price | Active listings |
| --- | ---: | ---: |
| Free | €0 | 3 |
| Pro | €29/month | 25 |
| Agency | €79/month | Unlimited |

Paid subscriptions use Stripe-hosted recurring Checkout. Create corresponding EUR monthly Stripe Prices, configure the Price IDs below, and register `/api/billing/webhook` in Stripe for `checkout.session.completed`, `customer.subscription.created`, `customer.subscription.updated`, `customer.subscription.deleted`, `invoice.paid`, and `invoice.payment_failed`. Configure the customer portal in Stripe to let customers manage or cancel subscriptions. The server verifies webhook signatures and treats signed subscription events as the source of paid-plan status. Paid checkout is unavailable until Stripe keys and both recurring Price IDs are configured.

Configure email delivery with `SMTP_HOST`, `SMTP_PORT`, `SMTP_FROM`, and (if required) `SMTP_USERNAME`/`SMTP_PASSWORD`. `SMTP_USE_STARTTLS=true` is the default; set `SMTP_USE_SSL=true` only when the SMTP provider requires implicit TLS. Set `PUBLIC_BASE_URL` to the canonical HTTPS origin used in email links and Stripe redirects.

Required deployment settings:

```dotenv
APP_ENV=production
SESSION_SECRET=<long-random-secret>
SESSION_COOKIE_SECURE=true
PUBLIC_BASE_URL=https://your-domain.ng
ADMIN_EMAILS=moderator@your-domain.ng
SMTP_HOST=<provider-host>
SMTP_PORT=587
SMTP_USERNAME=<provider-user>
SMTP_PASSWORD=<provider-secret>
SMTP_FROM=Janora <no-reply@your-domain.ng>
STRIPE_SECRET_KEY=<Stripe-secret>
STRIPE_WEBHOOK_SECRET=<Stripe-webhook-signing-secret>
STRIPE_PRICE_PRO=<EUR-29-monthly-price-id>
STRIPE_PRICE_AGENCY=<EUR-79-monthly-price-id>
```

Keep all secrets in a deployment secret manager. Set up Stripe webhook delivery and email sender-domain authentication (SPF/DKIM/DMARC) before public launch. Configure HTTPS, explicit `ALLOWED_HOSTS`, edge-level rate limiting, legal terms/privacy notices, backups, and durable media storage. SMTP delivery currently runs synchronously in the web request; use a transactional outbox and background worker as email volume grows.

## PostgreSQL

Create a PostgreSQL database and least-privilege application role. Configure secrets and allowed hostnames before applying migrations:

```powershell
$env:DATABASE_URL = "postgresql+psycopg://janora_app:YOUR_PASSWORD@localhost:5432/janora"
$env:ALLOWED_HOSTS = "your-domain.ng,www.your-domain.ng"
$env:APP_ENV = "production"
$env:SESSION_SECRET = "a-long-cryptographically-random-secret"
$env:SESSION_COOKIE_SECURE = "true"
alembic upgrade head
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

PostgreSQL schema upgrades are explicit; apply Alembic migrations before deploying. For SQLite, migrations are applied automatically at app startup. Store credentials in a deployment secret manager, terminate HTTPS at a trusted proxy, keep PostgreSQL private, and use managed backups and point-in-time recovery. Run the application with a production ASGI process manager behind a reverse proxy.

## API

- `GET /api/health`
- `GET /api/properties` — filters: `city`, `property_type`, `status` (`sale`/`rent`), `currency`, `min_price`, `max_price`, `min_bedrooms`, `keyword`, and `property_ref`.
- `GET /api/properties/{slug}`
- `POST /api/inquiries`
- `POST /api/accounts/register`, `POST /api/accounts/login`, `POST /api/accounts/logout`, `GET /api/accounts/me`
- `POST /api/accounts/verify-email`, `POST /api/accounts/resend-verification`
- `POST /api/accounts/password-reset`, `POST /api/accounts/password-reset/complete`
- `GET /api/billing/plans`, `POST /api/billing/checkout`, `POST /api/billing/portal`, `POST /api/billing/webhook`
- `POST /api/properties/{id}/reports`
- `GET /api/admin/properties`, `POST /api/admin/properties/{id}/moderate`, `GET /api/admin/reports`, `POST /api/admin/reports/{id}/review` (allowlisted verified administrator only).
- `POST /api/my/media`
- `GET`, `POST /api/my/properties`; `PUT`, `DELETE /api/my/properties/{id}` (authenticated owner only).

## Before a public launch

- Replace the development social links with Janora’s verified profile URLs.
- Publish legal terms, controller identity, privacy notice and retention/deletion policy for the markets served.
- Add platform support, edge-level rate limits/bot protection, and an asynchronous transactional email outbox before scaling.
- Configure a strong `SESSION_SECRET`, `SESSION_COOKIE_SECURE=true`, explicit `ALLOWED_HOSTS`, HTTPS and production database credentials.
- Use durable, access-controlled object storage/CDN for uploaded images and add backup/retention policies.
- Add real Janora Stripe Price IDs and test the complete checkout/webhook/cancellation lifecycle before enabling live charges.
