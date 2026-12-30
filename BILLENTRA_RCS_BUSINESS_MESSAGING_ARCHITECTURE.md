# Billentra RCS Business Messaging Architecture

Date: 2026-11-30 (Asia/Kolkata)  
Scope: read-only architecture audit and design. No application source, migration, database, credentials, provider configuration, or provider traffic was changed.

## Decision: CONDITIONAL — PLAN ONLY, NOT LIVE RBM READY

Billentra has SMS infrastructure and a small RCS pricing/billing scaffold, but it does **not** currently implement an RCS Business Messaging (RBM) platform. It must not represent the `google` SMS option, an RCS notification preference, a price quote, or a `mock_test` response as live Google RBM capability.

No real RCS/SMS request was made in this audit. The existing active database was not opened or changed. Repository Git state remains unavailable because the sandbox identity is not trusted by this checkout; that protection was not bypassed.

## Audit evidence and reuse matrix

| Area | Repository evidence | Status | Reuse boundary |
| --- | --- | --- | --- |
| SMS provider configuration | `sms_center.models.SMSProviderSettings` has `google`, `fast2sms`, `custom_http`; `sms_center.sms_service.send_sms()` selects a text-SMS gateway. | Implemented for SMS only. | Do not use it as an RBM agent credential store. It has one global row per provider, not tenant/agent isolation. |
| SMS templates and dispatch | `SMSTemplate`, `SMSLog`, signal-driven order/invoice/voucher/billing messages; `sms_center/views.py` and `/settings/sms/`. | Partly implemented SMS. | The rendering/audit pattern may be reused, but RCS messages need structured content, lifecycle and consent. |
| SMS credits / recharge | `SMSWallet`, `SMSWalletTransaction`, `SMSCreditPackage`, `SMSRechargeOrder`; lock/idempotency helpers in `sms_center.wallet_service`. | Implemented, with a design caveat. | Separate SMS ledger pattern is useful, but `deduct_sms_credits()` can fall back to the cash wallet, so it is not a usable RCS billing design. |
| RCS pricing | `wallet.rcs_pricing.get_rcs_pricing_quote()` recognizes text, rich card, carousel, rich media and suggested action. | Scaffold / illustrative quote only. | Rate values have no provider rate-card, tenant, currency, effective-date or contract evidence; do not bill from them. |
| RCS billing/dispatch | `wallet.rcs_billing.dispatch_rcs_message()` checks settings, returns `not_configured` when credentials are absent, and only simulates `mock_test`. | Safe fail-closed live dispatch, but incomplete. | Preserve its no-fake-live-result behavior. Replace direct cash-wallet debit with a dedicated RCS usage/billing policy. |
| RCS notification preference | `smart_dashboard.UserNotificationPreference.rcs_notifications`, `NotificationTemplate.channel`, `DeliveryLog.channel`; `_send_rcs()` invokes the scaffold. | Preference/enum only. | It does not prove device capability, consent, agent approval, inbound routing, or delivery. |
| Frontend | Financial Hub links `Manage SMS & RCS` to `/settings/sms/`; SMS dashboard is SMS-only. | No RCS Hub. | Build separately; do not label the existing SMS dashboard as RBM. |
| Webhooks / delivery receipts | No RCS URL route, signature verifier, raw-event store, callback idempotency key, or status reconciler found. | Missing. | Reuse the secure WhatsApp webhook patterns only after RBM provider contract review. |
| Consent/contact management | No RCS consent/contact model. WhatsApp has tenant-scoped `WhatsAppConsent`, STOP/START processing and campaign consent guards. | Missing for RCS. | Model the RCS domain separately; never silently reuse WhatsApp consent for RCS or SMS fallback. |
| Conversations/campaigns | No RCS conversation/message/campaign/agent model or RCS tests found. | Missing. | WhatsApp accounts, messages, templates and consent are useful design references, not an RCS implementation. |

### Existing provider limitations

`sms_center.sms_service.send_google_sms()` calls a configurable/placeholder HTTP endpoint with generic `to`, `sender_id`, and `message` fields. Its comment describes a gateway; it is not an implementation of the RBM Management API, RBM send API, brand verification, agent launch, capability check, or callback contract. A configured `GOOGLE_RBM_API_KEY` would make the existing RCS scaffold pass its configuration check, but it still has no provider transport and no safe activation workflow. This must remain blocked.

## RBM partner and launch dependencies

The implementation needs an approved RBM partner model (Billentra directly, or a contracted authorised provider) before any live connection is enabled. Google documents that every agent belongs to a brand, brand verification is required for launch, and launch approval is handled by Google, carriers, or both. Carrier-managed routes can require a direct carrier agreement. [Manage agents](https://developers.google.com/business-communications/rcs-business-messaging/guides/management-api/agents), [verify and launch](https://developers.google.com/business-communications/rcs-business-messaging/guides/launch), [launch approval](https://developers.google.com/business-communications/rcs-business-messaging/guides/launch/launch-approval).

Required non-code decisions/evidence:

1. RBM partner account ownership, permitted countries/carriers, commercial rate card, data-processing terms, support/SLA, and incident contacts.
2. Brand authority evidence, brand point of contact, website, privacy policy, terms, use case, opt-out wording and agent preview/test evidence.
3. Agent hosting region, billing category, brand assets, selected carriers and launch status per carrier.
4. Sandbox/test-device credentials isolated from production credentials; explicit live-release approval per tenant/brand.
5. Provider callback protocol: request authentication/signature or authenticated transport, retries, event IDs, payload schema/version, replay window and rate limits.

### Brand and agent workflow

`DRAFT -> ASSETS_READY -> SANDBOX -> VERIFICATION_SUBMITTED -> BRAND_VERIFIED -> LAUNCH_SUBMITTED -> LAUNCHED | REJECTED | SUSPENDED | TERMINATED`.

1. A tenant administrator creates a **draft** Brand record and assigns approved RBAC delegates.
2. The server validates mandatory assets and records the brand owner/authorisation evidence. The UI never claims verification.
3. A controlled provider adapter creates/links the provider Brand and Agent in sandbox, saving only opaque provider IDs and credential references.
4. A brand-authorised contact completes provider/carrier verification; Billentra records the provider’s authoritative status and timestamp.
5. The tenant submits a carrier/country launch request only after opt-out, privacy, terms and agent-flow review pass.
6. Provider callback/poll updates are append-only audit events. Only `LAUNCHED` on the intended carrier allows production dispatch.

## RCS message and conversation lifecycle

### Outbound lifecycle

`DRAFT -> VALIDATED -> CONSENT_CHECKED -> CAPABILITY_CHECKED -> QUEUED -> ACCEPTED_BY_PROVIDER -> SENT -> DELIVERED -> READ` with terminals `REJECTED`, `FAILED`, `EXPIRED`, `CANCELLED` and operational state `RECONCILIATION_PENDING`.

- Validate the structured payload against provider capability and media-policy rules before queuing.
- Use a tenant-scoped idempotency key and canonical payload hash. Same key/different hash is rejected.
- Resolve the recipient’s RBM/device capability through the selected provider, cache it only for a bounded time and never infer support from a phone number alone.
- Reserve/record RCS usage under a dedicated RCS billing record only after a contract-approved charging event. Provider acceptance, delivery and read are distinct facts.
- Treat timeout as `PENDING`/`RECONCILIATION_PENDING`, never success or failure. Google expressly advises against assuming a timeout means nondelivery. [RBM best practices](https://developers.google.com/business-communications/rcs-business-messaging/guides/learn/best-practices).
- Store provider callbacks as immutable raw-event envelopes, deduplicate by provider event ID plus payload digest, then project message state monotonically.

### Rich content and actions

The composer should support plain text, media, single rich cards, vertical carousels, suggested replies and supported suggested actions (open URL, dial, map/location, calendar and share location where the chosen provider/carrier/device supports them). Google specifies that rich-card rendering depends on device capabilities and screen size; a rich card can combine media, title/description and suggestions. [Rich cards](https://developers.google.com/business-communications/rcs-business-messaging/guides/learn/rich-cards). Suggested-action postback data is untrusted input and must map to a server allow-list, not URLs/commands supplied by the browser. [Send messages and suggestions](https://developers.google.com/business-communications/rcs-business-messaging/guides/build/messages/send).

### Inbound lifecycle and unified inbox

`PROVIDER_EVENT_RECEIVED -> AUTHENTICATED -> DEDUPLICATED -> TENANT/AGENT_RESOLVED -> NORMALIZED -> STORED -> ROUTED -> RESPONDED/ESCALATED`.

- Resolve tenant only from the configured provider account/agent mapping, never a client-supplied tenant ID.
- Persist a Conversation keyed by tenant + RCS agent + normalized participant identifier, and a Message/Event timeline with direction, provider IDs, content type, redacted payload references and delivery state.
- Give human agents access through tenant-scoped RBAC; audit every read, assignment and reply.
- Validate suggested-reply/action postbacks, inbound text and attachments against schemas and size/type limits. Quarantine unsupported media.

## SMS fallback policy

RCS fallback is a policy decision, not an automatic retry. Require all of:

1. A separately stored, current, auditable SMS consent for the same tenant, recipient and purpose.
2. A compatible approved SMS template/route, applicable DLT/other local compliance data, and an explicit allowed fallback reason (for example, `NOT_RCS_CAPABLE`, not arbitrary provider failure).
3. A channel-decision record linking the RCS attempt and SMS attempt without merging their provider IDs, charges or delivery states.
4. Frequency caps, quiet-hour and opt-out checks for both channels.

An RCS opt-out stops RCS immediately. It must not be interpreted as permission to send SMS. An SMS opt-out stops SMS. A unified preference may govern both only when explicit, separately captured consent covers both. No fallback occurs for OTP/security content unless the approved security policy explicitly permits it.

## Proposed additive domain model

Do not create these migrations until the isolated migration blocker is resolved and ownership/RBAC decisions are approved.

| Model | Core responsibility / constraints |
| --- | --- |
| `RCSProviderAccount` | Tenant, provider type, encrypted credential reference, environment, health, status, audit owner. Unique tenant/provider/environment. |
| `RCSBrand` / `RCSAgent` | Tenant ownership, provider opaque IDs, brand/agent assets, verification/launch state, carrier/country status, approval timestamps. No fabricated status. |
| `RCSContact` + `RCSConsent` | Tenant + normalized recipient + purpose/channel, source/evidence, opted-in/out/stopped timestamps, immutable consent events. Unique tenant/recipient/purpose/channel. |
| `RCSMessageTemplate` / `RCSCampaign` / `RCSCampaignRecipient` | Versioned structured payload, review/approval, scheduling, recipient eligibility snapshot, consent/capability decision; no mutable sent payload. |
| `RCSConversation` / `RCSMessage` | Tenant/agent/participant isolation, direction, normalized payload, provider message ID, delivery/read timestamps, immutable message event link. |
| `RCSProviderEvent` / `RCSWebhookReceipt` | Raw encrypted/redacted envelope reference, signature result, provider event ID, received time, payload digest, unique provider-account/event-id. |
| `RCSUsageRecord` / `RCSBillingEntry` | Separate channel/provider rate snapshot, usage state and reconciliation. Never use `SMSWallet`, `SMSWalletTransaction`, or cash `WalletTransaction` as the sole RCS source of truth. |

## Services, APIs and webhooks

### Server-side service boundaries

- `rcs.adapters.base`: capability, brand/agent management, send, status lookup, webhook verification; one adapter per approved provider.
- `rcs.services.authorization`: tenant, role, feature entitlement and agent-status gates.
- `rcs.services.consent`: consent/frequency/quiet-hours/fallback decision with reason codes.
- `rcs.services.composer`: schema validation and capability-aware safe degradation; no raw provider JSON from the UI.
- `rcs.services.dispatch`: outbox-based idempotent handoff, retry classification, timeout/reconciliation.
- `rcs.services.webhooks`: authenticate first, persist/dedupe receipt, enqueue processing, state projection and audit log.
- `rcs.services.billing`: isolated rate-card snapshot/reconciliation. Any optional cash settlement link must be an explicit separate posting, not a shared mutable balance.

### API boundary

Expose only tenant-scoped, RBAC-protected APIs: list/create draft brand/agent; status read; template/campaign draft/review; consent capture/revoke/export; conversation list/detail/assignment; structured send draft; delivery analytics; provider health. Require server-generated resource identifiers, object-level tenant checks, CSRF/session or scoped API token auth, pagination and rate limits. Do not expose provider credentials, raw callback payloads, full recipient numbers or provider debug responses.

Webhook routes must be provider-account scoped internally, use HTTPS, enforce body-size/time limits, verify provider signatures before parsing/trusting payload data, timestamp/replay validation where provided, unique event receipts and asynchronous processing. A 2xx acknowledgement is emitted only according to the selected provider’s documented retry contract.

## Messaging Hub frontend blueprint

Preserve the existing sidebar/header and separate `/settings/sms/` UI. Add a permission-gated Messaging Hub:

1. **Overview** — provider/agent health, launch state, RCS vs SMS usage cards and safety banners.
2. **RCS Business Messaging** — capability-aware send drafts and sandbox/live marker.
3. **Brand & Agent Management** — draft assets, verification/launch state timeline, carrier scope; no fake verify button.
4. **Unified Inbox** — tenant-filtered conversations, assignment, message/event drawer, safe attachment preview.
5. **Rich Composer** — text/media/cards/carousel/suggestions with exact provider validation preview.
6. **Templates, Campaigns, Automation** — approval state, schedule, consent/capability counts, pause/cancel; no direct bypass.
7. **Contacts & Consent** — source/evidence, purpose, opt-out, export/delete policy and per-channel preferences.
8. **Delivery Analytics** — accepted/sent/delivered/read/failed/expired/reconciled, provider/carrier segmentation and audit detail.
9. **SMS Management** — existing SMS dashboard remains separate.
10. **RCS Usage & Billing** — isolated provider and tenant rate snapshots, invoices/reconciliation; never present as wallet cash.
11. **Provider Settings** — RBAC-protected encrypted credentials, sandbox/live health check and rotation audit.

Every real action is icon-first, keyboard operable and focus-visible. Message IDs, delivery states, campaign recipients and receipts open same-page accessible drawers. Decorative labels do not become fake controls. Live send controls stay disabled with an explained reason until provider, agent, launch, consent and entitlement gates pass.

## Security and tenant controls

- Tenant ID/brand/agent/resource ownership is resolved server-side at every read/write and callback; client identifiers are selectors, never proof of authority.
- RBAC separates provider administrators, brand approvers, campaign managers, agents, analysts and auditors. Use least privilege and audit privileged actions.
- Encrypt credential material at rest using existing encrypted-field/key-management conventions; return only masked state and rotate without logging secrets.
- Consent is channel- and purpose-specific, records source/evidence/version/timestamp, processes STOP/START safely, and is rechecked immediately before dispatch.
- Use append-only provider receipts and idempotency keys to prevent duplicate callback transitions, duplicate billing and duplicate retries.
- Redact/partition PII, message content and media; retain only what policy and contract require. Do not log authorization headers, access tokens, recipient content or full callback payloads.
- Apply message/body/media limits, malware/content scanning where provider/contract requires, per-tenant/per-recipient rate limits, campaign caps and outbound circuit breakers.
- Keep RBM provider usage, SMS provider usage, RCS credits and cash wallet/accounting ledgers independently auditable. A shared reporting view may link opaque references but cannot merge balances.

## Ordered implementation phases and acceptance criteria

1. **Foundation:** resolve fresh isolated test DB migration collision; establish `rcs` bounded context, tenant ownership, RBAC and encrypted provider-account model.  
   *Acceptance:* fresh disposable DB; cross-tenant CRUD denial; secrets masked; no live request.
2. **Provider sandbox:** approved adapter interface, sandbox credentials, provider health/capability check and safe outbox.  
   *Acceptance:* no configured provider returns fail-closed; schema validation; no fake delivery; timeout is pending.
3. **Brand/agent lifecycle:** draft, verification evidence, provider status sync and launch gating.  
   *Acceptance:* unverified/unlaunched agent cannot send; carrier/country status is visible and sourced.
4. **Consent/contact/fallback:** RCS consent ledger, STOP/START, frequency rules, explicit SMS fallback evaluator.  
   *Acceptance:* opted-out/non-consented recipient blocked; RCS opt-out does not trigger SMS; tenant A cannot use tenant B consent.
5. **Conversation/webhook:** signed callback verification, raw-event dedupe, inbound normalization, unified inbox.  
   *Acceptance:* forged/replayed/duplicate event creates no duplicate message or bill; cross-agent callbacks reject.
6. **Rich composer/templates/campaigns:** structured cards/media/suggestions, review/versioning, scheduling and recipient eligibility.  
   *Acceptance:* unsupported capability/content rejects before dispatch; suggestion postback cannot invoke arbitrary URL/command.
7. **Usage/reconciliation/analytics:** separate rate-card and billing records, delivery/read analytics, discrepancy handling.  
   *Acceptance:* RCS/SMS/cash totals remain distinct; delayed provider events reconcile exactly once.
8. **Controlled rollout:** approved sandbox-to-live promotion, security review, partner certification, support/runbook and pilot tenant allow-list.  
   *Acceptance:* explicit release approval, monitoring/alerts, kill switch, incident drill; no broad live activation.

## Current blockers

- No approved RBM partner credentials, brand authority, agent launch status, carrier scope or documented rate card.
- No RBM provider adapter, capability discovery, signed webhook, conversation/inbox, RCS consent, campaign engine or RCS frontend.
- No RCS-specific automated tests were found.
- Existing SMS fallback to the cash wallet and illustrative RCS cash-wallet billing are incompatible with the required separate channel/billing design.
- The isolated Django test database migration collision must be repaired/reproduced safely before additive migration confidence can be established.

**Result: CONDITIONAL.** The architecture is ready for a narrowly scoped, fail-closed RCS foundation after the stated dependencies and test-database blocker are resolved. It is not authorised or technically ready for live RBM messaging.
