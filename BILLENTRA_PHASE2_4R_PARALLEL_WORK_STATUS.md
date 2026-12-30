# Phase 2.4-R — Financial/RCS Parallel Work Status

This is a non-schema, non-provider review. It does not assert database-backed workflows beyond the read-only consistency evidence.

## RCS non-schema review

- The existing provider contract is an explicit `RCSProviderAdapter` protocol with capability discovery and webhook verification. It is suitable for a sandbox/approved-provider implementation, but no live adapter or credentials were verified.
- The current hub supports tenant-scoped brand/agent and consent data management plus rich-draft validation. It explicitly labels the workspace as sandbox/draft-only. Its help text correctly identifies campaigns, delivery callbacks, billing reconciliation, and live messaging as future work.
- RCS consent and SMS fallback are distinct: `can_fallback_to_sms()` requires active consent for both channels and the same purpose. The usage model remains separate from SMS credits and cash wallet.
- Before a campaign feature is built, require: immutable template version + approval state; tenant/agent ownership; recipient segment snapshot; consent suppression audit; idempotency per campaign-recipient-template version; a server-side queue with retry/terminal state; provider event dedupe; and aggregate analytics derived only from verified events.

RCS decision: **CONDITIONAL**. Foundation and isolation contracts are present; live RBM, campaign/automation, provider reconciliation, and browser acceptance remain unverified/not implemented.

## Financial non-schema review

- The financial migration preserves the wallet/payment links instead of creating a new cash ledger. `FinancialOperation` is tenant-scoped and correlates an existing `WalletRechargeOrder` or `PaymentTransaction` where applicable.
- Event, outbox, provider-attempt, and ledger-posting-link tables provide separable lifecycle/audit boundaries. The migration’s tenant-service-idempotency constraint and event/attempt uniqueness constraints are present.
- Future financial work must retain a single authoritative cash posting path: an operation may link to an existing wallet transaction but must never debit SMS/RCS usage stores. Provider charges, SMS credits, RCS usage, and cash wallet postings need distinct ledger/accounting identities.
- Required safe test acceptance criteria: cross-tenant and role denial; same-key/same-payload idempotency; same-key/different-payload rejection; valid/invalid state transitions; outbox rollback; one-time event sequence; no duplicated wallet posting; refund/reversal correlation; and isolation from RCS/SMS credits.

Financial decision: **CONDITIONAL**. Migration state and architecture boundaries are consistent; no new database-backed workflow test was run in this read-only reconciliation task.

## Shared next gate

Do not start live provider work. First obtain operator-approved lock ownership and a stable backup/hash, then use a fresh isolated test database to run focused financial and RCS tests independently. A future active-database migration is not currently needed at the inspected point: the active migration plan was empty.
