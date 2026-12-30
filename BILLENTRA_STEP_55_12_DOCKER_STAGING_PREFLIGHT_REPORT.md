# BILLENTRA STEP 55.12 — DOCKER STAGING PREFLIGHT & SAFE BUILD REPORT

**Project:** JaisTech ERP / Billentra  
**Root:** `C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem`  
**Branch:** `phase2-design-production`  
**HEAD:** `fa15a2434c66e06d0ce858ef89fb39a211cdc637`  
**Verdict:** **BLOCKED — SAFETY GATE FAILED**

---

## 1. Docker Engine Reachability (Phase A)

Command executed:
```powershell
Set-Location "c:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem"; docker info --format "{{.ServerVersion}}"; docker compose config --services
```

Observed output:
- `WARNING: Error loading config file: open C:\Users\hp\.docker\config.json: Access is denied.`
- `permission denied while trying to connect to the docker API at npipe:////./pipe/docker_engine`
- `docker compose config --services` failed with `unknown flag: --services` (after config access denied).

**Result:** **BLOCKED** — Docker Engine named pipe (`npipe:////./pipe/docker_engine`) and `C:\Users\hp\.docker\config.json` are not accessible from the sandboxed shell. Per safety rules, `docker compose build` was not executed.

---

## 2. Staging Configuration & Isolation Audit (Phase B)

Inspected `Dockerfile.staging` and `docker-compose.yml`:

### `Dockerfile.staging`
- Base image: `python:3.12-slim`
- Installs system packages: `build-essential`, `libpq-dev`, `libfreetype6-dev`
- Copies `requirements.txt` and runs `pip install --no-cache-dir -r requirements.txt`
- Copies repository (`COPY . .`)
- Exposes port `8000`
- Entrypoint: `CMD ["gunicorn", "khatapro.wsgi:application", "--bind", "0.0.0.0:8000", "--workers", "2", "--timeout", "60"]`

### `docker-compose.yml`
- `web` service:
  - `build: .`
  - `command: sh -c "python manage.py migrate && python manage.py runserver 0.0.0.0:8000"`
  - `volumes: - .:/app` (mounts the entire host workspace, which includes local `db.sqlite3`, into `/app`)
  - `env_file: - .env.example`
- **Isolation Risk:** Mounting `.:/app` alongside `python manage.py migrate` on container startup risks touching the host workspace's `db.sqlite3` if `db` / PostgreSQL is not active or if settings fall back to SQLite.

---

## 3. Summary & Next Steps

- **Docker Build:** Not executed because `npipe:////./pipe/docker_engine` returned `permission denied` in the sandboxed environment.
- **Database Safety:** Local `db.sqlite3` was not touched.
- **Verdict:** **BLOCKED — SAFETY GATE FAILED** (Docker Engine pipe inaccessible from sandbox; `docker-compose.yml` also mounts `.:/app` and runs `migrate` on `web` startup).
