# Billentra Financial Super Hub — Phase 1 Architecture Audit

Date: 2026-11-30 (Asia/Kolkata)  
Scope: read-only repository and design audit; no migration, database write, provider call, payment, recharge, or financial transaction was performed.

## Decision: CONDITIONAL — READY FOR PHASE 2 FOUNDATION ONLY

The repository contains reusable wallet, payment-gateway, webhook, reconciliation, tenant-context, messaging-credit and UI components. It is not ready to expose real consumer transfer, QR, BBPS, telecom recharge, travel booking, payout, or PPI functions. Phase 2 may begin only as a foundation batch for a new tenant-scoped transaction engine and provider contracts, after resolving the test-database migration blocker and security decisions below.

## Repository state and safety baseline

- Actual repository: `C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem`.
- Git branch, HEAD and working tree: **unavailable**. Git rejects the current sandbox identity because the checkout belongs to the local `hp` user. This protection was not bypassed.
- Active database was not opened for writes. SQLite integrity was previously observed as `ok`; a later SHA read was blocked by an existing local process lock.
- No migration was created/applied, no source financial record was changed, and no external provider was contacted.

## Existing implementation map

| Area | Existing component | Evidence / reuse value | Audit assessment |
| --- | --- | --- | --- |
| Cash wallet | `wallet.Wallet` | One wallet per Django user; authoritative `balance_paise`, legacy Decimal mirror, total counters | Reusable for internal service wallet only; not tenant-owned PPI/bank balance. |
| Cash ledger | `wallet.WalletTransaction` | Entry type, status, idempotency key, before/after balance snapshot, source/reference/service metadata | Strong base but lacks full lifecycle/refund linkage/provider audit/state taxonomy. |
| Wallet mutation | `wallet.services.credit_wallet`, `debit_wallet`, `refund_wallet` | atomic blocks, row locks, positive values, debit idempotency | Reuse primitives; enforce tenant ownership and immutable/posting policy centrally. |
| Wallet recharge | `WalletRechargeOrder`, `wallet.dashboard_views` | Pending/success/failed/cancelled, Razorpay confirmation and webhook endpoint | Separate from `payments.PaymentTransaction`; duplicate payment concepts must converge by adapter, not data merge. |
| Wallet reconciliation | `wallet.services.reconcile_wallet` | Calculates expected balance from wallet ledger | Useful internal integrity check; current reversed-debit arithmetic requires a domain review. |
| Withdrawal | `WithdrawRequest` + legacy wrappers | Request/approve/paid record and payout reference | Not an integrated payout provider workflow; not ready for real withdrawal. |
| Payment gateways | `PaymentGatewayProvider`, `TenantPaymentGatewayConfig`, adapters/orchestrator | tenant config, encrypted credentials, test/live selection, opaque webhook token, health/test UI | Most reusable real-payment foundation. |
| Payment transaction | `payments.PaymentTransaction`, webhook event log, settlement service | gateway order/payment/event IDs, idempotency, provider webhook de-duplication | Reuse as merchant-collection domain; not yet universal consumer-service transaction aggregate. |
| Webhooks/refunds | `payments.views`, `payments.services.settlement`, adapter classes | signature checks and idempotent captured/refund tests | Good pattern; some legacy `payments.services.provider` implementations use development defaults and must not be reused for production. |
| SMS/RCS credits | `sms_center.SMSWallet`, transactions, wallet service | distinct credit accounting, provider settings and recharge order | Separate model exists; however SMS fallback can debit Central Wallet, so “always separate” is not currently absolute. |
| Demo services | `wallet.demo_provider.py` | deterministic, no network/database/ledger import, demo receipt | Correctly isolated; retain as demo-only contract. |
| UI | `/billing/wallet/`, dashboard template, shared detail modal | existing header/sidebar retained; demo catalog and ledger details | Reuse as shell; do not use demo results as financial history. |
| Tenant/RBAC | `core.services.business_context`, platform identity tenant models | owner resolution and permission helpers | Must become mandatory at every new financial boundary. |

## Existing URLs and integration surfaces

- `/billing/wallet/` — current authenticated wallet dashboard.
- `/billing/wallet/recharge/checkout/`, `/confirm/`, `/webhook/razorpay/` — legacy wallet recharge flow.
- `/billing/wallet/statement/export/`, `/settings/update/` — wallet statement/settings.
- `/billing/wallet/demo/execute/` — authenticated non-persistent demo result only.
- `payments/gateways/available/`, `payments/gateway/webhook/<token>/`, Razorpay webhook routes — gateway infrastructure.
- `core_settings` payment-gateway configure/test/disconnect/operations/reconcile/refund pages — tenant payment administration.
- `/settings/sms/` — separate messaging administration and credits.

## Duplicate and missing functionality

### Duplicates/overlap to contain, not delete

1. `WalletRechargeOrder` and `PaymentTransaction` both represent gateway-associated payment activity. Keep each historical model; introduce a future common transaction correlation ID instead of merging records.
2. `payments.services.provider` and `payments.services.adapters` both model provider integration. The adapter/orchestrator path is more suitable for future real providers; legacy provider defaults must be deprecated behind a compatibility boundary.
3. Cash wallet and SMS credit paths coexist. Preserve both, but make cash-wallet fallback a tenant-configured policy with an explicit customer disclosure and separate reporting.

### Missing or incomplete capabilities

- No tenant-scoped, provider-neutral transaction aggregate for consumer services.
- No approved recipient directory, beneficiary verification, transfer authorization/PIN, limits, velocity control, fraud/risk case management, or dispute workflow.
- No real UPI/QR acquisition, BBPS, mobile/DTH, payout/bank-transfer, travel or KYC adapter implementation.
- No first-class provider request/response record with redaction policy, retry schedule, reconciliation queue, or timeout state.
- No persistent non-financial demo activity history.
- Test DB setup currently blocks focused test execution with `distribution_appplatform already exists`; do not work around it by faking migrations.

## Central transaction engine blueprint

Introduce a **new tenant-scoped transaction orchestration domain** in Phase 2. It must not replace existing wallet/accounting/payment tables.

### Core aggregate: `FinancialOperation`

Required immutable identity: UUID public ID, tenant ID, actor user, service type, operation type, idempotency key scoped to tenant/service, correlation ID, source channel, currency, requested amount, provider selection, and sanitized request fingerprint.

Lifecycle state machine:

```text
INITIATED -> VALIDATED -> PENDING -> SUCCESS
                     \-> FAILED
PENDING -> RECONCILIATION_PENDING -> RECONCILED
SUCCESS -> REFUND_PENDING -> REFUNDED
PENDING/INITIATED -> CANCELLED
```

- Only explicit state-transition service methods may write state.
- Provider timeout becomes `RECONCILIATION_PENDING`, never `SUCCESS`.
- Idempotent retries return the original operation and never emit another provider request after success/pending acceptance.
- Provider callbacks are appended to a redacted immutable event stream keyed by provider event ID and payload hash.
- A success transition may issue an **outbox event**. Only the wallet/accounting posting worker consumes that event after ownership, amount, provider confirmation and posting-policy checks.
- Refunds/reversals are separate linked operations; never mutate original monetary entries.
- Read models provide modal/drawer detail timelines without exposing secret/raw payload content.

### Required supporting records

- `ProviderAttempt` (request fingerprint, result category, latency, redacted response, retry number).
- `ProviderWebhookEvent` (existing payment webhook log can be adapted/mapped, not duplicated blindly).
- `FinancialOperationEvent` immutable timeline.
- `RefundCase` and `DisputeCase` with SLA, evidence, owner and outcome.
- `RiskDecision` with policy version/reason codes, never raw secret or full PII.
- `LedgerPostingLink` pointing to existing wallet/accounting entries once actually posted.

## Provider adapter blueprint

Keep `wallet.demo_provider` entirely isolated. Build a provider registry based on existing `TenantPaymentGatewayConfig` patterns:

| Adapter family | Required methods | Current reusable basis | Gap |
| --- | --- | --- | --- |
| Payment gateway | create order, verify callback, refund, status/reconcile | `payments.services.adapters`, orchestrator | Normalize to operation state machine. |
| UPI/QR | create collect/intent/QR, verify, expiry, status | PhonePe/Paytm/Cashfree gateway adapter patterns | No authorised acquirer/UPI contract. |
| BBPS | validate biller, fetch bill, pay, complaint/status | none | Partner/Biller/BBPOU contract required. |
| Mobile/DTH | operator lookup, plans, recharge, status | demo catalog only | Aggregator contract and asynchronous reconciliation required. |
| Bank/payout | beneficiary verification, create payout, status, reversal | RazorpayX-shaped adapter, workforce payout records | Workforce payouts are not a general customer payout system. |
| Travel | search, price/revalidate, book, cancel, refund | demo catalog only | Licensed/authorised supplier and inventory lifecycle required. |

Every adapter must receive only server-side decrypted credentials, use explicit `demo/sandbox/live` environment, enforce timeout/retry budgets, map provider errors to safe internal codes, publish redacted events, and expose health/reconciliation capabilities. Normal users must never supply an endpoint or provider credential.

## Security and compliance dependency matrix

This section is an engineering dependency assessment, not legal advice or a statement of authorisation/compliance.

| Topic | Engineering requirement | External dependency / decision |
| --- | --- | --- |
| Payment Aggregation | tenant/merchant due diligence, escrow/nodal settlement separation, risk/fraud controls, dispute and audit evidence, card-data controls | Determine whether Billentra acts as a PA, a PG/technology provider, or an agent of an authorised PA. RBI PA Directions apply to PA business. [RBI PA Master Direction](https://www.rbi.org.in/Scripts/NotificationUser.aspx/Scripts/NotificationUser.aspx?Id=12896) |
| PPI / stored value | wallet classification, KYC tiers, limits, safeguarding, issue/reload/redemption controls | Internal service credit may differ from a PPI, but any transferable/reloadable consumer stored value needs specialist counsel and authorised partner/issuer design. [RBI PPI Directions](https://www.rbi.org.in/scripts/FS_Notification.aspx?Id=12156&Mode=0&fn=9) |
| BBPS | biller lifecycle, complaint handling, bill fetch/pay status, receipts, settlement/reconciliation | Join through an appropriate authorised BBPS participant/partner; do not simulate a live biller. [RBI BBPS directions index](https://www.rbi.org.in/Scripts/BS_ViewMasterDirections.aspx) |
| UPI, transfer, payout | beneficiary/merchant verification, per-transaction authorization, limits, callback evidence, chargeback/dispute path | Sponsor/acquirer/bank/PSP or authorised provider agreement. No raw UPI intent should be treated as confirmed payment. |
| KYC/AML/CFT | identity, sanctions/PEP policy, transaction monitoring, record retention and suspicious activity escalation | Regulated entity/partner obligations and legal/compliance program; do not claim KYC completion from an app profile. |
| Security | HSM/managed key strategy, encryption, secret rotation, network segmentation, logging redaction, access review, incident response | Independent security assessment, PCI DSS where card data scope applies; RBI directions prohibit storage of card credentials by PAs/merchants. [RBI clarification](https://rbi.org.in/scripts/BS_CircularIndexDisplay.aspx?Id=12050) |
| Consumer protection | transparent fees, terms, cancellation/refund disclosures, ticketing, SLA, grievance officer workflow | Legal review, provider-specific rules, support operation. |

## Frontend navigation blueprint

Retain current sidebar/header and Financial Hub shell. Progressive navigation:

1. **Overview** — real internal wallet summary, quick actions, operation alerts.
2. **Scan & Pay / Send / Receive** — only when a configured provider and entitlement exist; each opens a same-page stepper/drawer.
3. **Recharge & Bills** — discover → validate/fetch → review → authorize → pending/result; provider status always visible.
4. **Travel** — search → price confirmation → passenger details → review → provider booking → ticket/refund detail.
5. **Merchant services** — collection links, QR, invoices, settlement only for approved merchant integration.
6. **Transactions** — filterable operation timeline with modal details and receipt export.
7. **Refunds/disputes** — case status, evidence, support escalation.
8. **Security/settings** — device/session, limits, consent, notification and provider capability state.

All actionable controls should remain icon-first, keyboard accessible, focus-visible and clear about Demo/Sandbox/Live status. Existing demo cards remain demo-only until the corresponding provider capability is enabled server-side.

## Database and migration impact proposal

No migration in this phase. Before Phase 2, first repair/reproduce the isolated test migration conflict in a new disposable database.

Phase 2 likely needs additive models under a new `financial_operations` app (or an existing bounded payments domain after ownership review): operation, event, provider attempt, idempotency constraint, posting link, dispute/refund case. Do not alter historical wallet/payment tables or join them by mutable business logic. Enforce tenant foreign keys, immutable event append policy, indexed idempotency/correlation/provider-event keys, retention/redaction fields, and DB constraints for valid terminal states.

## Ordered roadmap (Phase 2–12)

1. **Phase 2 — Foundation:** test DB migration repair, transaction operation aggregate, state machine, idempotency, outbox, tenant/RBAC guards.
2. **Phase 3 — Gateway unification:** map current payment adapters/webhooks into operation attempts/events; harden timeout and reconciliation semantics.
3. **Phase 4 — Internal wallet posting:** posting-link policy, limits, double-entry/accounting review, refund/reversal operations; preserve legacy rows.
4. **Phase 5 — Provider administration:** extend tenant provider config with service capability, priority, health, encrypted credential rotation and approval/audit workflow.
5. **Phase 6 — QR/UPI sandbox:** authorised-partner sandbox adapter, QR expiry/status, secure callback and reconciliation tests.
6. **Phase 7 — BBPS/recharge sandbox:** biller/operator abstractions, fetch/pay state flows, receipts, complaint/status; no live rollout.
7. **Phase 8 — Transfer/payout sandbox:** approved beneficiary, authorization, limits, risk gates, payout reconciliation and reversals.
8. **Phase 9 — Transaction center:** operation search, safe detail drawer, receipt/export, refund/dispute UX.
9. **Phase 10 — Travel sandbox:** search/reprice/book/cancel adapters and passenger-data controls.
10. **Phase 11 — Risk/compliance operations:** KYC/merchant due diligence integration, fraud monitoring, limits, disputes, reporting and audit retention.
11. **Phase 12 — Controlled production readiness:** partner certification, security review, legal approval, operational runbooks, phased tenant rollout and monitoring.

## Risks, dependencies, and acceptance tests

### Blocking risks

- No documented regulatory/partner authorisation for real PA/PPI/BBPS/UPI/payout/travel operation.
- Wallet is user-scoped, whereas gateway configs are tenant-scoped; tenant ownership decisions are required before money movement.
- Current isolated test migration collision blocks confidence in fresh schema builds.
- Existing legacy provider service code contains development-default secret fallbacks; production paths must be audited/removed before activation.

### Minimum Phase 2 acceptance tests

- Fresh disposable test database builds with all migrations exactly once.
- Tenant A cannot read/create/update/reconcile Tenant B operations.
- Same idempotency key/same payload replays safely; same key/different payload rejects.
- Invalid transition, provider timeout, duplicate webhook, forged webhook, and delayed success callback cannot cause duplicate posting.
- Debit/refund/reversal ledger invariants and atomicity tests pass.
- Demo provider cannot create financial operation posting/ledger entries.
- Secrets/redacted provider payloads never reach logs, API responses, UI or detail drawers.
- Keyboard/modal/viewport/browser tests cover each enabled capability.

## Recommended first implementation batch

Start **Phase 2 only**: safely reproduce the test-db migration issue in a newly named disposable database; define the tenant-scoped `FinancialOperation` state machine and immutable event/idempotency contract; add isolated tests. Do not introduce real provider calls or migrate existing wallet/payment records in that batch.

## RCS Business Messaging architecture addendum

RCS is not treated as an SMS transport in this roadmap. The dedicated audit and blueprint is recorded in [BILLENTRA_RCS_BUSINESS_MESSAGING_ARCHITECTURE.md](BILLENTRA_RCS_BUSINESS_MESSAGING_ARCHITECTURE.md).

The repository contains an **unconfigured RCS pricing/billing scaffold**, not a live RCS for Business (RBM) platform: `wallet.rcs_pricing` recognizes text, rich-card, carousel, media and suggestion categories; `wallet.rcs_billing.dispatch_rcs_message()` deliberately returns `not_configured` unless an RBM key exists (except `mock_test`); `smart_dashboard` has an RCS notification preference and delivery-log enum. It has no RBM brand/agent model, RBM provider client, agent/capability discovery, signed inbound callback endpoint, RCS conversation store, tenant-scoped RCS consent record, campaign scheduler, or RCS management UI. The existing `sms_center` models, templates and credit wallet remain SMS-specific.

Phase 2 must first establish a separate tenant-scoped RCS domain and a provider-approved sandbox contract. It must not activate the current hard-coded illustrative RCS rate card or debit the cash wallet for RCS traffic. Google documents that an RBM agent belongs to a brand and must undergo brand verification and launch approval before it reaches RBM-capable users; carrier-managed launch may also require a direct carrier agreement. [Google RBM agent management](https://developers.google.com/business-communications/rcs-business-messaging/guides/management-api/agents), [Google verification and launch](https://developers.google.com/business-communications/rcs-business-messaging/guides/launch).
