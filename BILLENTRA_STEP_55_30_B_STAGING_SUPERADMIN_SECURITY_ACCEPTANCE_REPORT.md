# BILLENTRA STEP 55.30-B — STAGING SUPERADMIN SECURITY ACCEPTANCE REPORT

**Project:** JaisTech ERP / Billentra  
**Root:** `C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem`  
**Branch:** `phase2-design-production`  
**HEAD:** `fa15a2434c66e06d0ce858ef89fb39a211cdc637`  
**Overall Verdict:** **PENDING / BLOCKED IN SANDBOX** (Operator confirmation and host-side `docker compose exec` verification required)

---

## 1. Acceptance Checklist

| Check | Status | Notes |
| :--- | :--- | :--- |
| 1. Deployed image & source verification | **BLOCKED (Sandbox)** | Sandbox cannot access `npipe:////./pipe/docker_engine`. Local workspace source (`accounts/signals.py`, `accounts/apps.py`, `accounts/tests_superadmin_security.py`) verified in Steps 55.29 & 55.30-A. |
| 2. Security tests inside staging container | **BLOCKED (Sandbox)** | Run in normal Windows PowerShell (see Section 3). |
| 3. Non-mutating Django checks in staging | **BLOCKED (Sandbox)** | Run in normal Windows PowerShell (see Section 3). |
| 4. Read-only superuser audit (`admin`) | **BLOCKED (Sandbox)** | Run in normal Windows PowerShell (see Section 3). |
| 5. Password rotation evidence | **PENDING** | Awaiting operator confirmation that `changepassword admin` completed. |
| 6. Staging homepage HTTP 200 | **BLOCKED (Sandbox)** | Sandbox has no network access to host `127.0.0.1:8000`. |
| 7. Git & data safety | **PASS** | Branch `phase2-design-production`, HEAD `fa15a2434c66e06d0ce858ef89fb39a211cdc637`, `2314` uncommitted entries preserved. No migrations run; no business/account data modified. |

---

## 2. Historical Credential Exposure & Separate Scope

- **Historical Plaintext Credential Exposure:** Prior `post_migrate` runs printed default superadmin credentials to stdout/Docker logs. This is recorded as a security incident requiring operator review/redaction of accessible Docker logs and any retained copies. Historical logs are **NOT** claimed purged.
- **Physical Printer & Live Messaging Acceptance:** Separate scope — **NOT TESTED** in this step.

---

## 3. Exact Commands for Normal Windows PowerShell

Run these in **normal Windows PowerShell** and share the non-secret output:
```powershell
Set-Location "C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem"
docker compose -f docker-compose.staging.yml exec web python manage.py test accounts.tests_superadmin_security --verbosity 2
docker compose -f docker-compose.staging.yml exec web python manage.py check
docker compose -f docker-compose.staging.yml exec web python manage.py makemigrations --check --dry-run
docker compose -f docker-compose.staging.yml exec web python manage.py shell -c "from django.contrib.auth import get_user_model; U=get_user_model(); u=U.objects.filter(username='admin').first(); print('exists:', bool(u), 'active:', getattr(u,'is_active',None), 'staff:', getattr(u,'is_staff',None), 'superuser:', getattr(u,'is_superuser',None))"
Invoke-WebRequest -Uri http://127.0.0.1:8000/ -UseBasicParsing | Select-Object StatusCode
```
Also please confirm whether `docker compose -f docker-compose.staging.yml exec web python manage.py changepassword admin` has completed (do not share the password).
