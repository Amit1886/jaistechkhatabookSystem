# Batch 2 — Approval and Campaign Architecture (Design Only)

## Existing systems to reuse

- Content Studio `DesignVersion` for project snapshots.
- Video Studio template/project/render version records and source asset IDs.
- WhatsApp `BotTemplate` and `BroadcastCampaign` with its existing task dispatch/reporting path.
- SMS template/credit/log services and RCS consent/message/webhook/usage services.

## Additive design required before implementation

Create an approved, tenant-scoped content-reference/version entity—not a copied media table—with:

- immutable source reference (`content_studio`, `video_studio`, or channel template);
- channel conversion snapshot and variable schema;
- internal state: draft, submitted, changes requested, internally approved, rejected, archived;
- reviewer/comment/audit timestamps;
- separate provider state and provider reference;
- immutable approved revision, with edits producing a new revision.

A future campaign should reference that approved revision and use a tenant-scoped audience/consent snapshot. It must preflight channel-specific SMS credits, RCS usage, WhatsApp provider readiness, recipient eligibility, idempotency, rate-limit/queue state, retry/cancel, and callback-based delivery records. `queued` must never be represented as `sent`.

No model, migration, campaign button, queue job, recipient record, or dispatch was created in Batch 2.

Status: **BLOCKED FOR SCHEMA/QUEUE IMPLEMENTATION** pending explicit approval.
