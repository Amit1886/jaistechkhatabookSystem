# Multichannel Approval and Bulk Sender Audit

## Existing capability

WhatsApp already has owner-scoped `BroadcastCampaign`, a task dispatch path, and provider adapters. RCS has draft/message state, consent, signed webhook receipt dedupe, and usage foundation. SMS has templates, credits and delivery logs. These are independent systems and must remain so.

## Gaps

There is no verified unified internal content-version approval/audit workflow, no shared template reference bridge, no approved multi-channel audience snapshot, no channel-neutral queue, and no proven SMS/RCS campaign scheduler. Existing WhatsApp dispatch must not be repurposed as a generic bulk loop.

## Required safeguards before implementation

- Internal template version/review history separate from provider approval.
- Tenant/owner scoped audience snapshot with consent/opt-out exclusions recorded.
- Per-channel idempotency, rate limiting, queue/retry/cancel state, and separate credit preflight.
- Explicit confirmation and provider readiness gate before enqueue.
- Callback-derived delivery state only; queue state is never "sent".

No campaign, approval, recipient, queue, credit, or provider record was created in this batch. Status: **BLOCKED FOR IMPLEMENTATION** pending approved additive schema/design and isolated tests.
