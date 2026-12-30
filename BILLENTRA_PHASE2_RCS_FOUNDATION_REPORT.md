# Billentra Phase 2 — RCS Foundation Report

Date: 2026-11-30 (Asia/Kolkata)  
Status: **CONDITIONAL**

## Delivered foundation

- Added separate `rcs_messaging` domain; it does not repurpose SMS models, SMS credits or the cash wallet as RCS accounting.
- Added tenant-scoped provider-account, brand, agent, consent, conversation, message, webhook-receipt and RCS-usage records.
- Provider account secrets use the repository’s existing encrypted text-field mechanism and remain server-side.
- Added a provider adapter protocol only. No Google/partner transport is registered and no real RCS API can be called by this foundation.
- Rich-payload validation accepts only text, rich-card, carousel and media payload types with a strict suggested-action allow-list and label/count controls.
- Outbound draft service requires server-side tenant access, a launched agent and explicit RCS consent. It is a persisted validated draft, not provider dispatch.
- Signed webhook receipt service uses constant-time HMAC comparison and provider-event uniqueness. Separate RCS and SMS consent is required for an RCS-to-SMS fallback decision.

## Files changed

- `rcs_messaging/apps.py`, `models.py`, `adapters.py`, `services.py`, `tests.py`, `migrations/0001_initial.py`
- `khatapro/settings.py` — registers the additive app.

## Validation

| Check | Result |
| --- | --- |
| `manage.py check` with ephemeral test secret | PASS — no issues |
| `manage.py makemigrations --check --dry-run` | PASS — no changes detected |
| Python compile | PASS |
| Migration graph | `rcs_messaging.0001_initial` is pending only; it was **not applied** to the active database. |
| Focused tests | UNVERIFIED: no final test-run output was available; no PASS claim. |

## Security and tenant evidence

- All persistent primary resources are tenant-owned and use unique constraints that include the tenant where appropriate.
- Brand and agent cannot be considered launched merely because a provider credential exists; the agent launch state is explicit.
- The new code has no external transport, status fabrication, default live credentials or generic SMS/RCS provider reuse.
- Webhook receipt deduplication is per provider account/event ID; invalid or missing signature/secret rejects before receipt creation.
- RCS and SMS are separate consent channels. RCS opt-in alone returns `False` for SMS fallback.

## Remaining work

No Messaging Hub route/template was activated because the foundation migrations are intentionally pending; exposing DB-backed UI before an approved migration would create broken runtime pages. Brand verification/launch provider integration, capability API, inbound normalizer, templates/campaigns, scheduling, inbox UI, analytics and separate RCS rate-card reconciliation are next-phase work. No browser verification was performed.
