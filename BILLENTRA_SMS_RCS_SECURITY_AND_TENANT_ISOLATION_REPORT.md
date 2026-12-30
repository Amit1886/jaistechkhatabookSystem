# SMS/RCS Security and Tenant-Isolation Report

## SMS

- All new routes use `login_required`.
- Provider/template mutation is guarded server-side by `_global_messaging_admin()`; hiding a button is not the control.
- API keys use a password input and are never placed in list/template context. A blank edit preserves the stored value.
- Current SMS provider/template schema is global, with no tenant FK. Tenant-specific mutation was intentionally blocked rather than incorrectly inferred. Non-admin users see only safe provider status and enabled shared templates.

## RCS

- Existing hub resolves a tenant, calls `ensure_tenant_access`, and filters brands, agents, providers, conversations, messages, consent, and usage by that tenant.
- Detail lookup includes `conversation__tenant=tenant`, preventing direct cross-tenant message-ID access.
- RCS consent is channel/purpose scoped. SMS fallback requires both RCS and SMS consent; neither is inferred from the other.
- RCS usage records remain separate from SMS credit and cash wallet structures. No new debit path was added.
- Provider credential and webhook secret fields remain server-side encrypted fields and are not rendered.

## Test result

New focused tests cover named dashboard URLs, no admin paths, no API-key exposure, non-admin write denial, enabled-template filtering, and global-admin template create. Their isolated runner has no final result because migration bootstrap remains active; they are **not claimed as passed**. No active DB test or live dispatch was performed.

Status: **CONDITIONAL**. The global SMS model design is the principal limitation; tenant-owned provider/template configuration requires an approved additive schema design before it can be offered safely.
