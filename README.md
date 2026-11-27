# Profitly: Backend (Django API)

The analytics API for **Using Data Analytics to Identify Factors Affecting the Profitability of Small Businesses**. All monetary values are in Nigerian Naira (₦). There are no user accounts: each browser automatically gets a private workspace, stored in the session.

Frontend (React): https://github.com/Dazzldgreat/Using-Data-Analytics-to-Identify-Factors-Affecting-the-Profitability-of-Small-Businesses-frontend

## What it does

- **Single-business analysis** (`POST /api/assess/`): computes profit, margin, cost ratio and revenue per staff member. It also ranks the business against a benchmark of 96 Nigerian SMEs (or the user's own data once they have 10 or more businesses) and generates recommendations.
- **Dataset analytics** (`GET /api/analytics/`):
  - summary totals;
  - Pearson correlation of each factor (marketing spend, team size, business age, expenses, revenue) with profit margin;
  - quartile breakdowns;
  - industry comparisons;
  - plain-language insights.
- **Data management:** CSV upload (replace or append, ₦/N/NGN values accepted), add, edit and delete businesses, load sample data, and clear all data.

## Run locally

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
py manage.py migrate
py manage.py runserver 8001
```

The frontend's dev server forwards `/api` requests to port 8001.

## API

| Method | Path | Purpose |
| --- | --- | --- |
| GET / PATCH | `/api/workspace/` | Get or update the workspace (name, sector, location) |
| POST | `/api/assess/` | Analyse one business (`"save": true` also stores it) |
| GET | `/api/analytics/` | Full analytics for the workspace's businesses |
| POST | `/api/upload/` | Upload a CSV (`file`, `mode=replace\|append`) |
| POST | `/api/sample/` | Load the sample Nigerian SME dataset |
| POST | `/api/businesses/` | Add a business |
| PUT / DELETE | `/api/businesses/<id>/` | Update or delete a business |
| POST | `/api/businesses/clear/` | Delete all businesses |

Requests other than GET need the `X-CSRFToken` header. Its value is set by the `csrftoken` cookie, which `GET /api/workspace/` returns.

## CSV format

Required columns: `revenue`, `expenses`. Optional: `name`, `industry`, `marketing_spend`, `employees`, `business_age`. Limits: 5 MB per file and 5,000 businesses per workspace.

## Tests

```powershell
py manage.py test
```

## Deploy on Render

In the **New Web Service** form, use these settings:

| Setting | Value |
| --- | --- |
| Language | Python 3 |
| Branch | `main` |
| Root Directory | *(leave empty)* |
| Build Command | `pip install -r requirements.txt` |
| Start Command | `bash start.sh` |

Then add these environment variables:

| Key | Value |
| --- | --- |
| `DJANGO_SECRET_KEY` | click **Generate** |
| `DATABASE_URL` | *(optional)* a Postgres connection URL, so saved data survives restarts |

`start.sh` runs database migrations, then starts gunicorn. Render sets `RENDER` and `RENDER_EXTERNAL_HOSTNAME` automatically. These turn off debug mode, allow the Render hostname, and enable secure cookies.

After the deploy, open your service URL (for example `https://profitlify-render.onrender.com/`). You should see `{"service": "Profitly API", "status": "ok", ...}`.

**About the free plan:** the service sleeps after about 15 minutes without traffic and takes about a minute to wake up. Without `DATABASE_URL`, data is stored in SQLite and is reset whenever the service restarts or redeploys. Single-business analysis still works, since it doesn't need saved data.

Optional variables:
- `DJANGO_CSRF_TRUSTED_ORIGINS`: comma-separated; the default is `https://*.vercel.app`.
- `DJANGO_ALLOWED_HOSTS`: comma-separated.
- `DJANGO_DEBUG`: `1` turns on debug mode. Don't use it in production.
