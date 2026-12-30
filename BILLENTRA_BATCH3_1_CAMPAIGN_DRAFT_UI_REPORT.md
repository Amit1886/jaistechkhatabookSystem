# Batch 3.1 — Campaign Draft UI Report

The governance page includes a create-draft form that selects only an internally approved version for the active tenant. Server-side `create_campaign_draft()` copies the immutable approved content and media-reference snapshots and enforces a tenant idempotency key.

Displayed provider status remains the template version's independent provider status; internal approval is never relabeled as provider approval.

The UI and model deliberately exclude recipient selection, audience creation, send, queue, delivery, retry, bulk loop, balance debit, and provider calls. Until `0002_messaging_governance` is approved/applied, creation is blocked before any write.

Static template/URL validation passed. Database/browser workflow evidence is pending. Status: **CONDITIONAL**.
