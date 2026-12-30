# Batch 3 — Provider Approval Separation

Internal version status and provider status are separate fields.

- Internal: draft, submitted, under review, approved, changes requested, rejected, archived.
- Provider: not submitted, pending, approved, rejected, unknown, not applicable.

Internal approval never changes `provider_status`, creates a provider reference, launches an RCS agent, approves a WhatsApp template, or marks an SMS template/sender approved. Existing RCS rich validation and Studio compatibility preview remain local-only. WhatsApp compatibility continues to report provider approval required.

No provider credentials, response payloads, secrets, or real approval claims are stored by this batch.

Status: **PASS for separation design/implementation; CONDITIONAL for real provider evidence**.
