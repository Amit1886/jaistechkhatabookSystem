# Enterprise Dashboard Hub — Audit and Fix

## Purpose and decision

`/enterprise/enterprise-dashboard-hub` was a staff-only CRM summary page, not a tenant dashboard or an enterprise-control tool. It queried CRM pipelines, deals and customer profiles, then linked back to existing CRM lists/kanban. It had no distinct enterprise action, contained duplicate KPI cards, and used global query bases before optionally applying a company filter.

The canonical destination is the existing CRM dashboard: `/crm/dashboard/`.

## Implemented correction

- `enterprise_control_center.views.dashboard_hub` is now a compatibility endpoint.
- Authorised staff/superusers are redirected to `crm:dashboard`.
- An authenticated non-staff user receives `PermissionDenied` (HTTP 403), not a confusing dashboard, Admin redirect, or unrelated data.
- The legacy route remains so external/bookmarked links do not break.
- No dashboard template, CRM record, navigation structure, or database schema was deleted/changed.

## API audit

`/api/enterprise/dashboard/` is implemented by `enterprise_control.views.dashboard_api`, a bootstrap payload endpoint, not the former Hub view. It previously had no explicit authentication decorator. It now uses DRF `IsAuthenticated`; anonymous callers cannot obtain the bootstrap payload solely by knowing the URL.

## Verification / limitations

Source compilation passed. No DB-backed or browser test was started because isolated bootstrap processes remain active. The API is not yet a complete business-summary/alert/recommendation service; that requires a separately designed tenant-scoped aggregation service and tests.

Status: **CONDITIONAL**. The confusing duplicate Hub is removed from the user experience via safe redirect/restriction; Smart API expansion is not falsely claimed complete.
