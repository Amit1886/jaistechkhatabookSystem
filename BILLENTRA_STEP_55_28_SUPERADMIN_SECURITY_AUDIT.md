# BILLENTRA STEP 55.28 — STAGING SUPERADMIN BOOTSTRAP & CREDENTIAL SECURITY AUDIT

**Project:** JaisTech ERP / Billentra  
**Root:** `C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem`  
**Branch:** `phase2-design-production`  
**Mode:** Read-Only Security Audit (No code, account, or database changes made)

---

## 1. Exact Source Files & Line Numbers

1. **`accounts/signals.py` (lines 14–43):**
   - `@receiver(post_migrate)` -> `create_default_superadmin(sender, **kwargs)`
   - Reads `DJANGO_SUPERUSER_USERNAME`, `DJANGO_SUPERUSER_EMAIL`, `DJANGO_SUPERUSER_PASSWORD` with hardcoded fallback defaults.
   - Creates superuser if missing, or **unconditionally overwrites** `username`, `email`, `is_staff`, `is_superuser`, `is_active`, and `password` (`set_password(...)`) if a matching user exists.
   - Prints plaintext credentials to stdout (`"Default superadmin created: ..."` / `"Default superadmin ensured: ..."`).
2. **`accounts/apps.py` (lines 11–37):**
   - `AccountsConfig.ready()` imports `accounts.signals` (line 15).
   - Lines 21–37: Secondary `AUTO_CREATE_SUPERUSER` block (runs on `runserver`/`gunicorn` only when `AUTO_CREATE_SUPERUSER=true`), also using hardcoded fallback defaults.

---

## 2. Root Cause of Repeated Provisioning Messages

`post_migrate` is emitted **once for every installed Django app** during `python manage.py migrate`. Because `@receiver(post_migrate)` in `accounts/signals.py` is registered globally without filtering `sender` or checking `DEBUG` / environment flags, `create_default_superadmin` executes repeatedly during every migration run, overwriting the admin password and printing plaintext credentials to stdout each time.

---

## 3. Security Findings & Verification Status

| Check | Status | Finding |
| :--- | :--- | :--- |
| Existing password overwritten? | **VERIFIED (YES)** | `accounts/signals.py` lines 41–42 call `user.set_password(default_password)` and `user.save(...)` on every `post_migrate` if `DJANGO_SUPERUSER_PASSWORD` is unset (falling back to hardcoded default). |
| Default credential remains usable? | **VERIFIED (HIGH RISK)** | Because `create_default_superadmin` ran during staging `migrate` without `DJANGO_SUPERUSER_PASSWORD` set in `.env.staging`, the hardcoded default credential is active in staging. (Not tested via login per safety rules.) |
| Duplicate privileged accounts? | **NOT VERIFIED** | Staging PostgreSQL was not queried (read-only audit). Code uses `filter(username__iexact=...).first() or filter(email__iexact=...).first()`, so it targets one matching record. |
| Credentials written to logs? | **VERIFIED (YES)** | `accounts/signals.py` lines 33 & 43 print plaintext username and password to stdout. |
| `DEBUG=False` in `.env.staging`? | **VERIFIED (YES)** | Confirmed in Step 55.15/55.16. |
| `Dockerfile.staging` / `docker-compose.staging.yml` | **VERIFIED SAFE** | Neither runs `createsuperuser` or sets `AUTO_CREATE_SUPERUSER=true`. |

---

## 4. Staging Security Risks & Severity

- **CRITICAL:** Hardcoded default superadmin password applied automatically on every `migrate` when `DJANGO_SUPERUSER_PASSWORD` is unset.
- **HIGH:** Plaintext superadmin credentials printed to stdout/logs on every `post_migrate`.
- **MEDIUM:** Existing admin password silently reset on every `migrate`.

---

## 5. Recommended Minimal, Reversible Remediation (Awaiting Approval)

1. Remove automatic `post_migrate` superadmin creation/password-reset from `accounts/signals.py` (or gate it strictly behind `DEBUG=True` and explicit opt-in, **never** printing passwords and **never** overwriting existing users' passwords).
2. Remove hardcoded default password fallback from `accounts/apps.py` `AUTO_CREATE_SUPERUSER` block (require explicit `DJANGO_SUPERUSER_PASSWORD` if ever enabled).
3. Require one-time operator-controlled `python manage.py createsuperuser` (or `changepassword`) on staging.
4. **Tests required after remediation:**
   - Verify `post_migrate` does **not** create a superuser or reset passwords when `DEBUG=False`.
   - Verify `post_migrate` does **not** log plaintext passwords.
   - Verify `manage.py check` passes.

---

## 6. Acceptance

**SECURITY AUDIT COMPLETE — REMEDIATION REQUIRED BEFORE STAGING SIGN-OFF.**  
No files, accounts, or databases were modified in this step.
