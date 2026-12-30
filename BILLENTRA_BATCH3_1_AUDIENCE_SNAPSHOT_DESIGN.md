# Batch 3.1 — Audience Snapshot Design

## Existing sources

CRM leads carry mobile/email and a consent field; CRM customers reference user/company; Khata parties are owner-scoped and contain mobile/WhatsApp/SMS values. RCS consent is tenant/channel/purpose specific. WhatsApp has its own owner-scoped customer/contact and consent-processing paths. These cannot safely be merged into a new generic contact table.

## Proposed additive snapshot model (not implemented)

`MessagingAudienceSnapshot`: campaign draft FK, tenant FK, creator, audience definition JSON, source type/reference, created timestamp, immutable selection parameters.

`MessagingAudienceEligibility`: snapshot FK, source contact reference (app/model/pk only), channel, consent decision/reference, opt-out state, validation status, exclusion reason, checked timestamp. Store recipient values only where a future dispatch worker requires them and protect/minimise them; the default is a source reference plus eligibility outcome.

## Semantics

Selection resolves at snapshot time under tenant/owner scope. Missing recipient data, lack of channel-specific consent, opt-out, inaccessible owner, invalid number, and absent provider capability are explicit exclusions. Later source edits do not silently change a pending campaign audience. Any dispatch batch must consume the snapshot, revalidate immediately before queueing, and retain channel-specific idempotency/rate-limit state.

No models, snapshots, recipients, or dispatches were created in this batch.
