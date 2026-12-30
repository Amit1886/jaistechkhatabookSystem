# Phase 2.5 — RCS Business Messaging Gap Matrix

| Feature | Backend | Frontend | Tests | Live Provider | Status |
|---|---|---|---|---|---|
| Brand/Agent | Tenant models/lifecycle states | Draft list/create | Foundation | No | PARTIAL/DRAFT |
| Provider integration | Protocol only | Readiness/status | Contract only | No | BLOCKED ON ONBOARDING |
| Credentials | Encrypted server fields | Never rendered | Static review | No | SAFE FOUNDATION |
| Rich composer | Consent-gated validated draft | JSON draft form | Foundation + local contract | No | DRAFT ONLY |
| Rich cards | Validator shape | JSON input only | Partial | No | PARTIAL |
| Carousel | 2–10-card HTTPS validation | JSON input only | Local contract | No | PARTIAL |
| Templates | No persistent model/service | Explicitly marked absent | No | No | NOT IMPLEMENTED |
| Campaigns | No queue/audience model | Explicitly marked absent | No | No | NOT IMPLEMENTED |
| Scheduling | No scheduler | Explicitly marked absent | No | No | NOT IMPLEMENTED |
| Inbox | Tenant-scoped message list/detail | Hub table/modal | Route test | No | PARTIAL |
| Inbound messages | Model supports direction | Display only | No ingestion test | No | NOT IMPLEMENTED |
| Delivery callbacks | Signed receipt service | Analytics reads stored messages | Webhook unit test | No | FOUNDATION ONLY |
| Read receipts | Status enum/model | Count shown | No callback test | No | FOUNDATION ONLY |
| Consent/opt-out | Tenant/channel/purpose model | Consent form | Foundation | No | IMPLEMENTED FOUNDATION |
| Fallback | Both-channel-consent rule | Informational | Foundation | No | IMPLEMENTED FOUNDATION |
| Analytics | Tenant status aggregation | Summary card | Static/local only | No | PARTIAL |
| Billing/usage | Separate RCSUsageRecord | Count/status only | Foundation | No | FOUNDATION ONLY |
| Webhook security | HMAC verify + provider-event dedupe | No monitoring screen | Foundation | No | IMPLEMENTED FOUNDATION |
| Tenant isolation | Tenant filters + service guard | Tenant hub | Foundation | No | IMPLEMENTED FOUNDATION |

No placeholder is treated as a live RBM capability. Google RBM/authorized-provider credentials, agent launch approval, test-device verification, callback registration, dispatch, reconciliation, campaigns, and persistent template workflows remain pending.
