# Batch 3 — Campaign Foundation Report

## Implemented

`MessagingCampaignDraft` is an additive, tenant-scoped draft model. It references an **internally approved** `MessagingTemplateVersion` and copies its approved content/media references into a campaign snapshot. It contains channel, intended provider/sender, scheduling configuration, creator, limited non-dispatch states, and tenant-scoped idempotency.

Implemented states: `DRAFT`, `VALIDATION_FAILED`, `PENDING_APPROVAL`, `APPROVED`, `SCHEDULED`, `CANCELLED`.

There are deliberately no send/delivered states, queue action, audience write, recipient loop, provider call, or credit debit path.

## Audience snapshot design

Future implementation must reference—not clone—CRM/customer/lead source records, record a timestamped eligibility/consent/opt-out result per recipient, and exclude unconsented/unowned contacts before queueing. Snapshot records require an approved additive schema and dedicated tenant tests.

Status: **CONDITIONAL** — safe campaign-draft reference/snapshot foundation only; bulk dispatch is not implemented.
