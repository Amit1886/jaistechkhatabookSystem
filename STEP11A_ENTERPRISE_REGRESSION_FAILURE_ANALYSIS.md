# STEP 11A — ENTERPRISE CONTROL REGRESSION FAILURE ANALYSIS (ISSUE A)

**Project:** JaisTech ERP / Billentra  
**Branch:** `phase2-design-production`  
**HEAD Commit:** `b05a93ef8d6acca6162723ca9bbe6fb4961427f2`  
**Investigation Date:** 2026-11-28  
**Mode:** Strictly Read-Only Diagnosis + Fresh Isolated DB Verification (Zero App/Test/DB Mutations)

---

## 1. Executive Conclusion

1. **All 59 errors reproduce identically on a brand-new, clean isolated database (`phase11a_clean_ec`, without `--keepdb`)**:
   - Command:
     ```powershell
     $env:BILLENTRA_TEST_RUN_ID="phase11a_clean_ec"; $env:PYTHONUNBUFFERED="1"; .\.venv\Scripts\python.exe manage.py test enterprise_control.tests enterprise_control.tests_pos_checkout_auth --settings=khatapro.test_settings -v 2
     ```
   - Result: `Ran 59 tests in 279.644s` — **`FAILED (errors=59)`**, **`EXIT_CLEAN_EC=1`** (`0` passed, `0` assertion failures, `59` `setUp()` errors).
2. **Root Cause Is NOT `--keepdb` Reuse and NOT a Phase 11A Regression:**
   - The errors are caused by a pre-existing architectural conflict between **`accounts/signals.py` (`create_default_superadmin`, attached to `@receiver(post_migrate)`)** and **hardcoded fixture creation inside `setUp()`** of two pre-existing untracked test modules (`enterprise_control/tests.py` and `enterprise_control/tests_pos_checkout_auth.py`).
   - During test database creation (`migrate`) and after every `TransactionTestCase` database `flush`, Django dispatches `post_migrate`, causing `create_default_superadmin` to insert `User(username="admin", email="admin@example.com")` before any test `setUp()` executes.
   - None of the 59 test bodies executed; 100% failed inside `setUp()` at `User.objects.create_user(...)`. Meanwhile, all three non-colliding `enterprise_control` security/ABAC/precedence suites (`tests_abac`, `tests_permission_precedence`, `tests_security_audit`) passed **`209/209`** (`EXIT_EC_CORE=0`).

---

## 2. Exact Failing Test Classes & Test Methods (`59/59`)

### 2.1 `enterprise_control.tests` — `51` Errors (`ValidationError` on `username="admin"`)

All `51` errors occur across `9` subclasses of `RbacWriteTestBase(TestCase)` inside `RbacWriteTestBase.setUp()` (`enterprise_control/tests.py:57`):

| Test Class | Error Count | Failing Test Methods |
|---|---:|---|
| `ApgsCorrectnessTests` | 4 | `test_23_effective_matches_apgs`, `test_24_reset_falls_back_to_role`, `test_25_explicit_deny_beats_role`, `test_26_explicit_allow_overrides_role_absence` |
| `AssignRoleTemplateTests` | 6 | `test_12_assign_existing_role_template`, `test_12b_assign_by_key_string`, `test_13_inactive_template_rejected`, `test_13b_nonexistent_template_rejected`, `test_14_existing_overrides_preserved`, `test_29_no_override_seeding_on_role_assignment` |
| `AuthorizationTests` | 6 | `test_31_unauthorized_actor_rejected`, `test_31b_unauthorized_actor_rejected_bulk`, `test_31c_unauthorized_actor_rejected_reset`, `test_31d_unauthorized_actor_rejected_role`, `test_31e_none_actor_rejected`, `test_32_authorized_actor_succeeds` |
| `BulkSetUserPermissionsTests` | 7 | `test_07_bulk_allow`, `test_08_bulk_deny`, `test_09_bulk_reset`, `test_10_invalid_permission_rejected_atomically`, `test_11_bulk_atomic_on_failure`, `test_bulk_idempotent_allow`, `test_bulk_none_removes_rows` |
| `CacheInvalidationTests` | 4 | `test_30_cache_invalidated_after_write`, `test_30b_cache_invalidated_after_bulk`, `test_30c_cache_invalidated_after_reset`, `test_30d_cache_owner_inheritance_invalidated` |
| `LegacyCompatibilityTests` | 4 | `test_19_permissions_json_unchanged`, `test_20_billing_role_fields_unchanged`, `test_21_user_feature_override_unchanged`, `test_22_legacy_bridge_tests_still_pass` |
| `NoOverrideFloodingTests` | 3 | `test_27_none_creates_zero_rows`, `test_28_reset_no_none_rows`, `test_29_role_assignment_no_seed` |
| `SellerScopeTests` | 4 | `test_15_global_override_works`, `test_16_seller_a_does_not_affect_b`, `test_17_seller_beats_global`, `test_18_reset_seller_preserves_global` |
| `SetUserPermissionTests` | 13 | `test_01_none_to_allow`, `test_02_allow_to_deny`, `test_03_deny_to_allow`, `test_04_allow_to_none_removes_row`, `test_05_deny_to_none_removes_row`, `test_06_none_remains_no_row`, `test_23_allow_effective_matches_apgs`, `test_24_deny_beats_role`, `test_25_allow_overrides_role_absence`, `test_27_none_creates_zero_rows`, `test_dotted_key_normalized`, `test_inactive_permission_rejected`, `test_invalid_effect_rejected` |

Exact exception observed on the clean DB (`steps/10460/output.txt:1132-1142`):
```text
File "enterprise_control\tests.py", line 57, in setUp
  self.admin = User.objects.create_user(
File "accounts\models.py", line 280, in save
  raise ValidationError("A user with that username already exists (case-insensitive).")
django.core.exceptions.ValidationError: ['A user with that username already exists (case-insensitive).']
```

### 2.2 `enterprise_control.tests_pos_checkout_auth` — `8` Errors (`IntegrityError` on `accounts_user.email`)

All `8` errors occur inside `PosCheckoutAuthTests(TransactionTestCase).setUp()` (`enterprise_control/tests_pos_checkout_auth.py:77`):

1. `test_abac_deny_returns_403`
2. `test_abac_exception_returns_403_no_side_effects`
3. `test_apgs_deny_returns_403`
4. `test_authenticated_without_pos_create_returns_403`
5. `test_authorized_user_checkout_succeeds`
6. `test_invalid_token_returns_401`
7. `test_no_token_returns_401`
8. `test_refresh_token_returns_401`

Exact exception observed on the clean DB (`steps/10460/output.txt` tail):
```text
File "enterprise_control\tests_pos_checkout_auth.py", line 77, in setUp
  self.owner = User.objects.create_user(
File "accounts\models.py", line 289, in save
  super().save(*args, **kwargs)
...
django.db.utils.IntegrityError: UNIQUE constraint failed: accounts_user.email
```

---

## 3. Verified Mechanical Root Cause

### Step 1: `post_migrate` Signal Unconditionally Seeds `admin` / `admin@example.com`
`accounts/signals.py` (`lines 18–43`) hooks Django's `post_migrate` signal directly:
- Reads `DJANGO_SUPERUSER_USERNAME` (default `"admin"`), `DJANGO_SUPERUSER_EMAIL` (default `"admin@example.com"`), and `DJANGO_SUPERUSER_PASSWORD` (default `"Admin@123"`).
- Checks `User.objects.filter(username__iexact=default_username).first() or User.objects.filter(email__iexact=default_email).first()`.
- When absent, creates `User(username="admin", email="admin@example.com")` and prints `Default superadmin created: admin / [REDACTED]
- Note: Unlike `AccountsConfig.ready()` (`accounts/apps.py:18-22`), which checks `"runserver" not in sys.argv and "gunicorn" not in sys.argv` and `AUTO_CREATE_SUPERUSER == "true"`, `accounts/signals.py` has **no test-environment guard** and fires on **every `post_migrate` event** (once per installed app during test DB creation, AND again after every `TransactionTestCase` flush).

### Step 2: Why `RbacWriteTestBase` Fails with `ValidationError`
In `enterprise_control/tests.py:57-62`:
```python
self.admin = User.objects.create_user(
    email="admin@example.com",
    password="pass12345",
    username="admin",
    mobile="9990001001",
)
```
Because `accounts/models.py:273-280` enforces case-insensitive `username` uniqueness inside `User.save()` *before* hitting SQLite's `email` unique index, attempting to create `username="admin"` raises `ValidationError` on all `51` `TestCase` tests (which run inside rollbacks preserving the `post_migrate`-seeded `admin` row).

### Step 3: Why `PosCheckoutAuthTests` (`TransactionTestCase`) Fails with `IntegrityError`
In `enterprise_control/tests_pos_checkout_auth.py:77-82`:
```python
self.owner = User.objects.create_user(
    email="admin@example.com",
    password="pass12345",
    username="pos_admin",
    mobile="9900000000",
)
```
Even though Django flushes `accounts_user` before/after `TransactionTestCase` tests, `task-10460.log` (`lines 486-558`, `566-643`, etc.) directly proves Django's `post_migrate` signal fires immediately after each `flush`:
```text
test_abac_deny_returns_403 ... ERROR
Default superadmin created: admin / [REDACTED]
Default superadmin ensured: admin / [REDACTED]
... (~79 times, once per remaining app)
```
Because `PosCheckoutAuthTests` uses `username="pos_admin"`, it passes `User.save()`'s `username__iexact` check and then fails immediately at SQLite insert with `IntegrityError: UNIQUE constraint failed: accounts_user.email` against the newly re-seeded `admin@example.com` row.

### Step 4: Contrast With Passing Suites (`209/209`)
- `enterprise_control/tests_abac.py:91-114` uses distinct fixture identities (`abac_owner@example.com`, `abac_user@example.com`, `abac_stranger@example.com`).
- `enterprise_control/tests_permission_precedence.py` and `enterprise_control/tests_security_audit.py` also avoid `admin` / `admin@example.com`.
- `accounts/tests.py:196-199` explicitly uses `User.objects.get_or_create(email="admin@example.com", ...)` instead of `create_user(...)`.
- As a result, `tests_abac`, `tests_permission_precedence`, and `tests_security_audit` all pass (`209/209`, `EXIT_EC_CORE=0`).

---

## 4. Evidence Classification & Relation to Phase 11A

| Category | Finding |
|---|---|
| **Verified Facts** | - Clean isolated non-`--keepdb` run (`phase11a_clean_ec`) reproduced `59/59` setup errors in `279.644s` (`EXIT_CLEAN_EC=1`).<br>- All `51` `enterprise_control.tests` errors fail at `enterprise_control/tests.py:57` (`accounts/models.py:280` `ValidationError`).<br>- All `8` `enterprise_control.tests_pos_checkout_auth` errors fail at `enterprise_control/tests_pos_checkout_auth.py:77` (`sqlite3.IntegrityError: UNIQUE constraint failed: accounts_user.email`).<br>- `accounts/signals.py` unconditionally creates `admin`/`admin@example.com` on `post_migrate` (including after every `TransactionTestCase` `flush`). |
| **Historical / Git Evidence** | - `accounts/signals.py` introduced `@receiver(post_migrate) create_default_superadmin` with `"admin"` / `"admin@example.com"` as early as commit `382badd9` (`2026-02-07`) and kept it in `e1294e69` (`2026-06-04`); uncommitted working-tree edits (`M accounts/signals.py`) expanded it to upsert/ensure `"admin"` / `"admin@example.com"` via env defaults.<br>- `enterprise_control/tests.py` and `enterprise_control/tests_pos_checkout_auth.py` are untracked (`??`) pre-Phase-11A Step 2B-A / Step 2G Phase B test files. |
| **Assumptions / Non-Claims** | - Because the `59` test bodies never executed due to `setUp()` failure, their assertions were not exercised at runtime in this investigation. No production application defect is established or disproven *inside* those 59 test bodies; however, it IS verified that Phase 11A made zero edits to `accounts/signals.py`, `accounts/models.py`, `enterprise_control/tests.py`, or `enterprise_control/tests_pos_checkout_auth.py`. |

**Attribution to Phase 11A:** **None.** Zero overlap with Phase 11A inspection endpoints, `business_context.py`, or `db.sqlite3`. Primary database integrity verified untouched (`PRAGMA integrity_check: ok`, SHA-256 `E7C81490DEBC0029788615FE512CE8A2E331BEF3DC06B8D0C6FDA37113C7B64F`).

---

## 5. Minimal Remediation Guidance (For Separate Follow-Up Task)

Do **not** alter `accounts/signals.py` or test assertions as part of Phase 11A. In a separate non-Phase-11A cleanup change, either:
1. Avoid colliding fixtures in `enterprise_control/tests.py` and `enterprise_control/tests_pos_checkout_auth.py` (use unique fixture emails/usernames such as `rbac_admin@example.com` / `pos_admin@example.com`), **or**
2. Guard `accounts/signals.py:create_default_superadmin` during Django test runs (unless explicitly requested) while letting `accounts/tests.py:196` test `create_default_superadmin` directly.
