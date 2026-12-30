# Batch 3.1 — Approval Frontend Report

## Implemented UI

The existing RCS Hub now links to `/messaging/rcs/governance/` (`rcs_messaging:governance_dashboard`). It is not a second editor or media library.

When the governance migration is available, it provides:

- My Drafts (draft/changes-requested versions)
- Submitted/under-review queue excluding the creator's own versions
- Approved/rejected/changes-requested state visibility
- Version history and same-page details modal for snapshot/media/review history
- Submit/approve server-backed actions
- Campaign-draft form limited to approved versions
- provider approval status displayed separately from internal status

Before migration approval, it presents a clear unavailable message and blocks all governance writes. No deceptive controls are shown as functional.

## Authorization

The UI routes call existing tenant access enforcement and governance services. The server rejects self-approval, unauthorised review, invalid state transitions, and cross-tenant version access. Rejection/changes-requested actions require a reason in the service. Reviewer assignment is not yet supported because the current minimal schema intentionally has no assignment field; existing policy derives reviewers from tenant owner/superuser or explicit permission.

## Verification

Template loading and URL reverse/resolve passed. Browser/responsive/keyboard/role integration tests are not run, so acceptance is **CONDITIONAL**.
