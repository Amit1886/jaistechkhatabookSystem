# BILLENTRA STEP 55.15 — STAGING IMAGE & CONTAINER STARTUP READINESS AUDIT

**Project:** JaisTech ERP / Billentra  
**Root:** `C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem`  
**Branch:** `phase2-design-production`  
**HEAD:** `fa15a2434c66e06d0ce858ef89fb39a211cdc637`

---

## 1. Executive Summary & Phase E Startup Gate Verdicts

| Gate | Verdict | Notes |
| :--- | :--- | :--- |
| 1. Docker image build | **PASS (Host)** | `jaistechkhatabooksystem-web:latest` built on Windows host (`Dockerfile.staging`, ~446s). Worker-profile images (`celery_worker`, `celery_beat`, `fastapi_service`) were not built unless `--profile workers` is passed. |
| 2. PostgreSQL readiness | **PASS** | `db_staging` (`postgres:16-alpine`), dedicated volume `billentra_staging_pgdata`, healthcheck `pg_isready`, no public port exposure. |
| 3. Redis readiness | **PASS** | `redis_staging` (`redis:7-alpine`), healthcheck `redis-cli ping`, no public port exposure. |
| 4. Django configuration readiness | **BLOCKED** | `.env.staging` still contains placeholder values (`replace-with-...`) for `DJANGO_SECRET_KEY` and `DATABASE_URL` (`POSTGRES_PASSWORD`). |
| 5. Complete staging stack startup readiness | **BLOCKED** | Blocked until `.env.staging` placeholders are replaced with real staging-only values. |

---

## 2. Sandbox vs Host Discrepancy & Image Inventory

- **Windows Host Evidence:** Docker Desktop (`desktop-linux`, Engine 29.10.1, Compose 5.8.1) successfully validated `docker-compose.staging.yml` and built `jaistechkhatabooksystem-web:latest` using `Dockerfile.staging` (~446s).
- **Sandbox Limitation:** The sandboxed shell cannot access `npipe:////./pipe/docker_engine` or `C:\Users\hp\.docker\config.json`.
- **Host Verification Commands (for Image ID & metadata):**
```powershell
docker images jaistechkhatabooksystem-web:latest
docker image inspect jaistechkhatabooksystem-web:latest --format "{{.Id}} {{.Created}}"
```

---

## 3. Per-Service Audit (`docker-compose.staging.yml`)

| Service | Image / Build | Dockerfile | Env Source | `depends_on` | Healthcheck | Volume | Ports | Startup Command | Auto-Migrate? |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `db_staging` | `postgres:16-alpine` | N/A | Compose env | None | `pg_isready` | `billentra_staging_pgdata` | None | Default | No |
| `redis_staging` | `redis:7-alpine` | N/A | None | None | `redis-cli ping` | None | None | Default | No |
| `web` | `build: .` | `Dockerfile.staging` | `.env.staging` | `db_staging`, `redis_staging` (healthy) | None | None | `8000:8000` | `gunicorn khatapro.wsgi:application --bind 0.0.0.0:8000 --workers 2 --timeout 60` | No |
| `celery_worker` (`workers` profile) | `build: .` | `Dockerfile.staging` | `.env.staging` | `db_staging`, `redis_staging` (healthy) | None | None | None | `celery -A khatapro worker -l info --concurrency=2` | No |
| `celery_beat` (`workers` profile) | `build: .` | `Dockerfile.staging` | `.env.staging` | `db_staging`, `redis_staging` (healthy) | None | None | None | `celery -A khatapro beat -l info` | No |
| `fastapi_service` (`workers` profile) | `build: .` | `Dockerfile.staging` | `.env.staging` | `db_staging`, `redis_staging` (healthy) | None | None | None | `uvicorn fastapi_service.main:app --host 0.0.0.0 --port 9000` | No |

---

## 4. Django Startup, Data Isolation & Integration Safety Checks

- `DEBUG`: `False` (PASS)
- `ALLOWED_HOSTS`: `localhost,127.0.0.1,web` (PASS)
- `PAYMENT_DEMO_MODE`: `True` (PASS)
- `KAFKA_ENABLED`: `False` (PASS)
- `DJANGO_SECRET_KEY`: Length 56, **IS_PLACEHOLDER: True** (BLOCKED)
- `DATABASE_URL`: Points to PostgreSQL `db_staging`, **IS_PLACEHOLDER: True** (BLOCKED)
- `khatapro.wsgi:application`: Imports cleanly (`WSGI_APP_OK: True`) (PASS)
- **Host SQLite isolation:** No `.:/app` or `db.sqlite3` bind mount; `.dockerignore` excludes `db.sqlite3` and `_appdata/`.

---

## 5. Exact Blockers & Safe Next Steps

1. Replace the placeholder `DJANGO_SECRET_KEY`, `POSTGRES_PASSWORD`, and `DATABASE_URL` in `.env.staging` with dedicated staging-only values (do not reuse dev/prod secrets).
2. Once `.env.staging` has non-placeholder values, start only the isolated staging stack in normal Windows PowerShell:
```powershell
Set-Location "C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem"
docker compose -f docker-compose.staging.yml up -d
```
