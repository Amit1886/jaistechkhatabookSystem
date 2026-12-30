# Batch 3.2 — Browser Acceptance Report

Browser acceptance: **NOT RUN / BLOCKED**.

No local server was started and no authorised browser session was used because an existing database-owning/test process remains active. The governance page is intentionally migration-aware: until `rcs_messaging.0002_messaging_governance` is applied, it renders a clear unavailable message and prevents state-changing actions.

Static evidence only:

- RCS Hub and governance templates load.
- Governance URL reverses to `/messaging/rcs/governance/`.
- Same-page version comparison modal markup exists.
- Campaign-draft form targets the server-side governance route.

Required later browser checks: creator/reviewer/unauthorised staff/tenant-admin/superuser roles; draft/review/history/status/modal/campaign flows; permission-denied state; desktop/tablet/mobile; keyboard; loading/error/empty states. None are claimed passed.
