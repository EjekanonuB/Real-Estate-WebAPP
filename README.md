# Velora Real Estate

A responsive European property-discovery site with a FastAPI API and a relational database. PostgreSQL is the production database; SQLite is used automatically for local development.

## Run locally

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
$env:SEED_DEMO_DATA = "true"
uvicorn app.main:app --reload
```

Open [http://127.0.0.1:8000](http://127.0.0.1:8000). Demo listings are seeded into the local SQLite database. The database file is `velora.db`.

## PostgreSQL

Create a PostgreSQL database and application role, then set the connection string and allowed hostnames before running migrations:

```powershell
$env:DATABASE_URL = "postgresql+psycopg://velora_app:YOUR_PASSWORD@localhost:5432/velora"
$env:ALLOWED_HOSTS = "your-domain.eu,www.your-domain.eu"
alembic upgrade head
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

The app does not create PostgreSQL tables at runtime; apply schema changes with Alembic before deploying. Keep database credentials in your deployment secret store, not in source control. Configure TLS at the ingress/load balancer and use a managed PostgreSQL service with automated backups, point-in-time recovery, monitoring, and private networking.

## API

- `GET /api/health` — database-backed readiness check.
- `GET /api/properties` — published sale listings; supports `city`, `property_type`, and `max_price` filters.
- `GET /api/properties/{slug}` — one published property.
- `POST /api/inquiries` — submit a property enquiry with explicit contact consent.

The browser stores favourites locally; no account or tracking cookies are required. Inquiry data is personal data: restrict database access, define a retention/deletion policy, and publish the firm's actual privacy notice and controller details before accepting real customer enquiries. Property images and sample content are illustrative.

## Production checklist

- Set explicit `ALLOWED_HOSTS` and, only if using a separate frontend, explicit `CORS_ORIGINS`.
- Terminate HTTPS at a trusted proxy; do not expose PostgreSQL publicly.
- Use a least-privilege database role and rotate secrets.
- Add edge-level rate limiting and bot protection to `/api/inquiries`.
- Use managed object storage/CDN for approved listing media; avoid relying on demo image URLs.
- Add monitoring, audit/retention workflows, and backups before handling live customer data.
