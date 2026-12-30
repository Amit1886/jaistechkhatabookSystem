# Batch 3.2 — Audience Snapshot Review

## Reusable source records

- CRM Leads: owner/company-scoped records with mobile/email and consent input.
- CRM CustomerProfile: user/company relationship.
- Khata Party: owner-scoped mobile, SMS and WhatsApp contact fields.
- RCSConsent: tenant + recipient hash + channel + purpose + opt-in/stop state.
- WhatsAppConsent: owner/phone scoped opt-in and STOP handling.

## Eligibility policy

- SMS: owned recipient reference, usable SMS number, required consent/purpose once a channel policy is configured, no explicit opt-out, valid provider/sender and separate SMS-credit preflight.
- RCS: active tenant, RCS-specific consent/purpose, no stop state, agent/provider/capability eligibility, separate RCS usage preflight.
- WhatsApp: owner-scoped recipient, WhatsApp consent/no STOP, approved official template/provider readiness, separate WhatsApp billing preflight.

## Snapshot design outcome

Use a tenant/campaign-owned immutable definition plus reference-only eligibility rows (`source app/model/pk`, channel decision, consent reference, exclusion code, checked timestamp). Do not duplicate contact PII by default. Revalidate immediately before a future queue action; audience changes after snapshot cannot silently add recipients. Missing consent, opt-out, invalid/unreachable details, cross-owner reference and unavailable provider are exclusions.

No snapshot, recipient copy, queue, campaign dispatch, provider call, or debit was created. Status: **DESIGN REVIEW PASS; IMPLEMENTATION NOT APPLICABLE in Batch 3.2**.
