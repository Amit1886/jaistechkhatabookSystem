# Batch 3.2 — Role and Tenant Security Report

## Enforced boundaries

- Every governance mutation first invokes existing `ensure_tenant_access`.
- Version UI/detail/action lookup includes the active tenant.
- Reviewer policy is server-side: tenant owner, superuser, or an active tenant member with existing `rcs_messaging.approve` authorization.
- A version creator is explicitly denied approval/rejection of their own version.
- Campaign creation requires an internally approved template version from the same tenant.
- Studio/video asset references are rechecked against owner/public/completed-render rules; source files are not copied.
- Provider status is independent from internal approval state.

## Reviewer assignment audit

No messaging reviewer-assignment model/service exists. Existing workforce assignments are unrelated to content governance and cannot safely be repurposed. No global reviewer role was created. The safe future extension is an optional tenant-scoped reviewer-assignment reference to existing membership/permission data, with assignment audit, expiry, and no cross-tenant user FK.

## Runtime result

Permission/tenant lifecycle tests are **NOT RUN** because `0002` is not applied in an isolated completed test DB. Browser account-role verification is also not run.

Status: **CONDITIONAL** — server-side design/code present; runtime evidence pending.
