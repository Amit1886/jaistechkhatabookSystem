# Batch 3 — Security and Test Report

## Implemented security controls

- Every governance service method calls existing tenant access enforcement.
- Reviewer action requires tenant owner/superuser or existing explicit approval permission plus active membership.
- Creators cannot approve/reject their own version.
- Asset references are validated against current owner/public access without media-file copying.
- Approved version content/media/channel/language/source references are immutable.
- Campaign draft requires an approved version from the same tenant and snapshots the approved content.
- Provider approval is isolated from internal approval; no credential field was added.

## Tests prepared

Focused test cases were added for version increments, independent provider status, self-approval denial, authorised approval, approved-snapshot immutability, campaign snapshot, and cross-tenant denial.

## Execution evidence and blocker

Source compilation was started. `makemigrations rcs_messaging --check --dry-run` did not reach a final result after Django bootstrap while existing Python/test processes remained active. No duplicate DB test bootstrap was started, no migration was applied, and no active database was touched.

Therefore no Batch 3 database-backed test is claimed passed. Browser testing was not run.

Status: **CONDITIONAL**.
