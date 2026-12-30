# Billentra Quotation Approval Completion

## Final status: PARTIAL — backend and isolated automated verification PASS; browser acceptance remains pending

## Existing implementation discovered

The requested lifecycle was already implemented before this handoff, so no duplicate approval/conversion code was added.

- `commerce.Quotation.Status` contains `draft`, `sent`, `verified`, `approved`, `rejected`, and `converted`.
- `commerce.services.quotations.transition_status()` performs locked status changes and creates actor/timestamp audit rows through `QuotationAuditLog`.
- The status service permits internal approval only from Sent/Verified; it rejects invalid state changes and forbids changes after Converted/Rejected.
- `assert_convertible()` rejects expired, rejected, draft/sent/unapproved quotations. `convert_quotation_to_order()` additionally enforces tenant ownership, actor permission, source item tenant safety, and one linked Order.
- The conversion records `converted_order`, `converted_at`, `converted_by`, and a `convert` audit event, then returns/opens the linked Order on a retry.
- The detail template renders Approve only for authorized managers, shows Convert only for an eligible approved/non-expired quotation, and explicitly states that internal approval is **not** customer acceptance.
- `QuotationAdmin` scopes non-superuser records and foreign-key choices by tenant, exposes approval/conversion fields, and has a read-only audit inline. Admin bulk actions reuse the same status/conversion services.

Customer acceptance remains distinct: no customer-acceptance field/event was added or inferred, and the UI/audit wording states that internal approval does not constitute customer evidence.

## Actual gaps fixed in this task

None. Read-only source audit found the handoff requirements already implemented. The only file created by this task is this completion report.

## Files verified

- `commerce/models.py`
- `commerce/services/quotations.py`
- `commerce/views.py`
- `commerce/urls.py`
- `commerce/admin.py`
- `commerce/templates/commerce/quotation_detail.html`
- `commerce/tests_quotation_order_conversion.py`
- `commerce/migrations/0031_orderitem_source_description_and_more.py`
- `commerce/migrations/0032_orderitem_conversion_line_snapshots.py`

## Approval, rejection, conversion, and audit behaviour

| Requirement | Evidence |
| --- | --- |
| Draft / Sent / Approved / Rejected / Converted | Defined by model state choices; `verified` is an additional internal stage. |
| Approve/reject permissions | Status action endpoints require POST and require tenant owner or superuser; status service separately validates a status actor. |
| Actor/timestamp history | `QuotationAuditLog` stores action, from/to status, actor, note and `performed_at`; conversion actor/time also live on Quotation. |
| Convert eligibility | Template hides/disables ineligible conversion; backend requires `approved`, unexpired, non-rejected quotation. |
| Duplicate prevention | Existing linked order is returned only if all links/tenant/party state are consistent; otherwise conversion fails closed. |
| Original data preservation | Conversion creates OrderItem snapshot/source fields; source quotation item is not mutated. |
| Linked order opening | Existing conversion action redirects to `commerce:order_detail`; normal conversion form resolves the same linked order. |

## Permission and tenant verification

Focused tests cover cross-tenant owner and actor denial, foreign party/product denial, subuser permission requirements, non-owner status rejection, tenant-scoped admin querysets and foreign-key options, and read-only audit history.

## Isolated test result

Command executed on 2026-12-12:

```powershell
$env:BILLENTRA_TEST_RUN_ID='b2-frontend-final-20261212'
.\.venv\Scripts\python.exe manage.py test commerce.tests_quotation_order_conversion --settings=khatapro.test_settings --keepdb --verbosity 1
```

Result: **PASS — 28 tests, 58.485 seconds, exit code 0.** Django system check reported no issues. The runner used only the configured isolated test database under `%TEMP%\billentra-isolated-tests\django-test-b2-frontend-final-20261212.sqlite3`.

Expected warning logs occurred for asserted negative cases: invalid Order conversion input (`400`), non-owner reject (`403`), and GET calls to POST-only approve/reject actions (`405`). They are covered expected behaviours, not failures.

## Browser verification

**PENDING.** The existing Batch B2 report documents that prior viewport screenshots were not adequate responsive evidence. No browser, provider, customer acceptance, or outbound share action was initiated in this completion pass.

## Database safety

- No active `db.sqlite3` read, write, migration, reset, copy, or repair occurred.
- No production/development financial record was modified.
- No migration was applied to the active database.
- Existing dirty worktree was preserved; no destructive Git operation ran.

## Remaining blockers

1. Re-capture clean responsive browser evidence for quotation detail/conversion/order detail.
2. Verify controlled Print/Share delivery only with approved test recipients/providers.
3. Identify intended deployment database and run the approved read-only duplicate-reference investigation before any deployment/migration.
4. Batch C remains separate: SalesVoucher per-line quotation discount propagation, partial invoicing, and tax calculation have not been changed here.
