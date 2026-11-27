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

## Configuration

Set `DJANGO_SECRET_KEY` and `DJANGO_DEBUG=0` in the environment before deploying.
