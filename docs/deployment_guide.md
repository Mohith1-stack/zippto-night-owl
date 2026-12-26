# Zippto Night Owl — Cloud & Database Deployment Guide

This guide describes the exact configuration required to connect **PostgreSQL 18**, deploy the FastAPI backend on **Render**, deploy the React frontend on **Vercel**, and publish to **GitHub**.

---

## 1. Local or Managed PostgreSQL 18 Setup

1. Create database `zippto_night_owl` and least-privilege user `zippto_app` using [`analytics/sql/00_create_app_user.sql`](../analytics/sql/00_create_app_user.sql) (do **not** run production apps as superuser `postgres`).
2. Copy `.env.example` to `.env` locally (never commit `.env`), or set environment variables directly in Render:
   ```text
   APP_ENV=production
   DATABASE_URL=postgresql+psycopg2://zippto_app:<STRONG_PASSWORD>@<POSTGRES_HOST>:5432/zippto_night_owl?sslmode=require
   ALLOW_SQLITE_FALLBACK=false
   ```
3. Run controlled initial migration, chunked load, row reconciliation, and `EXPLAIN ANALYZE` once against PostgreSQL:
   ```bash
   cd backend
   python scripts/deploy_postgres.py
   ```
4. Verify readiness endpoint returns HTTP `200` with `"analytics_source": "postgresql"` and `"schema_ready": true`:
   ```bash
   curl -sS http://localhost:8000/api/ready
   ```

---

## 2. Render Backend Deployment (`render.yaml`)

1. Connect the public GitHub repository in Render → **New + → Blueprint** (or Web Service using `backend/`).
2. Confirm settings (defined in `render.yaml`):
   - **Root Directory:** `backend`
   - **Build Command:** `pip install -r requirements.txt`
   - **Start Command:** `uvicorn app.main:app --host 0.0.0.0 --port $PORT --proxy-headers`
   - **Health Check Path:** `/api/ready`
3. Set secrets/environment variables in the Render Dashboard:
   - `APP_ENV=production`
   - `ALLOW_SQLITE_FALLBACK=false`
   - `DATABASE_URL` → linked Render Managed PostgreSQL (`zippto-night-owl-db`, TLS enabled)
   - `CORS_ORIGINS` → `https://<your-vercel-app>.vercel.app`
   - `AI_PROVIDER=none` *(or set `AI_PROVIDER=openai_compatible`, `AI_BASE_URL`, `AI_API_KEY`, `AI_MODEL`)*
4. After provisioning, execute the one-time warehouse load from a Render Shell (or locally against the External Database URL with `sslmode=require`):
   ```bash
   python scripts/deploy_postgres.py
   ```

---

## 3. Vercel Frontend Deployment (`frontend/vercel.json`)

1. Import the GitHub repository in Vercel:
   - **Root Directory:** `frontend`
   - **Framework Preset:** `Vite`
   - **Build Command:** `npm run build`
   - **Output Directory:** `dist`
2. Configure environment variable in Vercel:
   - `VITE_API_BASE_URL=https://<your-render-service>.onrender.com`
3. `frontend/vercel.json` automatically configures SPA fallback rewrites (`/(.*) -> /index.html`) so hard refreshes on nested routes (`/unit-economics`, `/experiment`, `/assistant`, etc.) work reliably.

---

## 4. Public GitHub Repository Publication

```bash
cd zippto-night-owl
git init -b main
python backend/scripts/security_and_secrets_scan.py
git add .
git commit -m "Release Zippto Night Owl analytics platform and final reports"
gh repo create zippto-night-owl --public --source=. --remote=origin --push
```
*(Note: No `.env`, `*.db`, `data/raw/*.csv`, or `node_modules/` will be committed due to `.gitignore`.)*
