# CloudKitchen OS

Multi-tenant platform for cloud kitchens and restaurants: Swiggy and Zomato order intake,
kitchen display (KDS), inventory and recipe costing, Razorpay payments, GST invoices and
FSSAI batch records. Backend: Python, FastAPI, PostgreSQL.

## Run locally (Mac)

```bash
cp .env.example .env          # then change every password and secret
docker compose up -d --build  # PostgreSQL, Redis, API (runs migrations first)
open http://localhost:8000/docs
```

Optional AI services (Ollama, MLflow): `docker compose --profile ai up -d`.

First steps in the API docs:

1. `POST /api/v1/auth/signup` creates your restaurant and owner login, and returns a token.
2. Click **Authorize** and paste the token.
3. `PUT /api/v1/tenants/me/integrations` saves the Swiggy and Zomato webhook secrets.
4. Give Swiggy `https://<your-domain>/api/webhooks/<your-slug>/swiggy` (and the Zomato one).
5. In dev, `POST /api/webhooks/mock` creates a test order without an aggregator.

## Tests

```bash
cd backend
pip install -r requirements-dev.txt
pytest                      # SQLite
TEST_DATABASE_URL=postgresql+psycopg://ck:ckpass@localhost:5432/cloudkitchen_test pytest
```

The PostgreSQL run uses the real migrations and checks row-level security. Use a role that
is not a superuser, since superusers bypass row-level security. CI runs both.

## How the data is kept safe

- Every business table has a `tenant_id`. Queries filter on it, and PostgreSQL row-level
  security blocks any row from another restaurant even if a query forgets.
- The API connects as `ck_app`, a normal role. Migrations run as the table owner.
- Aggregator webhooks are refused without a valid HMAC-SHA256 signature
  (`X-Swiggy-Signature`, `X-Zomato-Signature`). Each restaurant has its own secret.
- Razorpay webhooks are checked against `RAZORPAY_WEBHOOK_SECRET`. Payment amounts come from
  the saved order, never from the client.
- Secrets live only in environment variables (`.env` locally, a secret manager in the cloud).

## What is real and what is still a placeholder

| Area | State |
| --- | --- |
| Login, restaurants, roles (owner, manager, staff) | Real |
| Swiggy and Zomato webhooks | Real signature check and storage. Payload field names are guesses until we get the partner API docs |
| Orders, KDS queue and live WebSocket feed | Real. The live feed works within one API process; use Redis pub/sub before running several |
| Inventory, recipes, stock deduction | Real |
| Razorpay | Real Orders API call and webhook. Needs sandbox keys in `.env` |
| GST invoices and GSTR-1 summary | Real 5% calculation (HSN 9963). Aggregator orders are flagged as Section 9(5), where Swiggy or Zomato pays the GST. No IRN, because e-invoicing applies to B2B and these are B2C bills. Have your CA confirm |
| FSSAI licence, batches, compliance check | Real records. The check only reports what is recorded |
| AI agents (`/api/v1/agents/*`, `backend/app/agents/`) | **Mock**: fixed sample answers, marked `"mock": true` |
| Dashboard (`frontend/dashboard/*.html`) | **Design mock-up** with sample data, not connected to the API |
| Terraform (`infra/`) | Placeholder |

## Layout

```text
backend/
  app/api/        routers (auth, tenants, webhooks, orders, kds, inventory, payments, fssai, agents)
  app/db/         models and session (tenant binding)
  app/services/   razorpay, gst, realtime
  alembic/        migrations (0001 creates tables and row-level security)
  tests/
docker/postgres/  creates the ck_app role on first start
docs/             architecture write-up
frontend/         dashboard mock-up
```
