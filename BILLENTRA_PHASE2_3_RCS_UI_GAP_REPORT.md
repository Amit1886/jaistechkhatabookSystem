# Billentra Phase 2.3 — RCS UI Gap Report

Date: 2026-11-30 (Asia/Kolkata)

| User-facing section | Current state | Safe disposition |
| --- | --- | --- |
| Messaging overview | Implemented in `/messaging/rcs/` | Tenant metrics / fail-closed banner |
| Brand & Agent Management | Partial | Sandbox brand draft and lifecycle display; no provider submission/verification button |
| Rich Composer | Partial | Validated draft JSON only; no dispatch or billing |
| Unified Inbox | Partial | Tenant-filtered message list/detail; no inbound provider pipeline or assignment |
| Contacts & Consent | Partial | RCS/SMS-purpose consent capture; no contact directory/import/audit timeline UI |
| Templates | Missing | Blocked pending versioned template models and validation policy |
| Campaigns / scheduling / queues | Missing | Blocked pending consent-safe recipient segmentation, queue/outbox and rate limits |
| Automation | Missing | Blocked pending approved trigger contracts and delivery pipeline |
| Delivery analytics | Missing | Blocked pending provider callback/state projection |
| RCS credits & billing | Partial model only | Separate usage record exists; pricing, recharge, statement and reconciliation are blocked |
| Provider settings | Admin/model only | Blocked pending an approved RBM adapter and privileged secure configuration UI |
| Webhook monitoring | Receipt model only | Blocked pending provider-specific endpoint, signature protocol and event normalizer |
| SMS management | Existing | Remains `/settings/sms/`, separate from RCS |

No fake menus or buttons were added for blocked areas. The existing Hub labels provider delivery as disabled and offers no control that could claim live RBM status.

Priority: provider adapter and signed RBM webhook first; then inbound/status projection; then templates/campaign queues; then separately approved RCS billing/reconciliation.
