# BILLENTRA Batch B — Closure and Deployment Readiness Audit

**Audit scope:** read-only review of the current worktree, Git metadata, Batch B migration source, and quotation/order UI source. No active database was opened or queried.

## Final status

**BLOCKED — DATABASE INVESTIGATION REQUIRED**

The active database is modified in Git and its modification origin is **UNKNOWN**. Its quotation/order duplicate status has not been checked. The migration’s duplicate guard was exercised only through the prior isolated SQLite test run. Additionally, Batch B has no explicit Skip control, and browser behavior for print/share was not tested.

## A. Git and database safety

- `git status --short` reports a heavily changed worktree: 2,645 status entries in this snapshot. The database is listed as `M db.sqlite3`. Batch B files and numerous unrelated files are also modified or untracked.
- Git’s index metadata lists `db.sqlite3` as a tracked path whose indexed blob is empty. `git check-ignore -v db.sqlite3` produced no output, so the path is not reported as ignored.
- `git --no-pager log --oneline --all -- db.sqlite3` shows historical commits touching this path, but that history does not establish when the current working-tree modification occurred.
- A prior Batch B completion report also records `db.sqlite3` as modified, but does not establish its status before Batch B began. No reliable pre-Batch-B status evidence was found.
- **Modification origin: UNKNOWN.** No database contents, hashes, sizes, or records were inspected for this audit. No checkout, restore, reset, clean, copy, migration, or database query was run.
- Current Git status is a status snapshot only; no unrelated worktree changes were changed or reverted.

## B. Migration preflight safety

Files reviewed:

- `commerce/migrations/0031_orderitem_source_description_and_more.py`
- `commerce/migrations/0032_orderitem_conversion_line_snapshots.py`

Findings:

1. Migration 0031 runs `check_no_duplicate_quotation_orders` before its schema operations, including the conditional unique constraint.
2. The preflight uses the historical `Order` model and the migration connection alias to group non-null quotation references and count duplicates. It performs a read-only query; it does not save, delete, merge, or rewrite records.
3. If duplicates are found, it raises `RuntimeError` with up to 20 quotation IDs/counts and an omitted-results note when appropriate. Because this is the first operation, the duplicate case stops before fields or the constraint are applied.
4. The constraint is declared after the preflight as a conditional unique constraint on non-null `Order.quotation` references. The migration does not intentionally bypass the constraint, and the isolated SQLite migration/test run applied it successfully.
5. Migration 0032 adds snapshot/discount fields with defaults and widens the description field; it contains no data-reconciliation operation.
6. **Database-engine coverage is limited.** The project settings can select a database through `DATABASE_URL`; only isolated SQLite was exercised. The source does not include an explicit backend capability guard around this partial/conditional unique constraint. Enforcement on any configured non-SQLite engine is therefore **not verified** and must not be assumed from the SQLite result.

No migration was run against the active database.

## C. Guided workflow review

| Behavior | Exists in source? | Verification |
|---|---|---|
| Quotation conversion | Yes. The interactive POST calls the canonical conversion service; the prior focused isolated suite included the conversion POST path. | Automated isolated tests passed; not browser-tested. |
| Order item editing | Quantity, price, and discount controls are present on prefilled quotation rows. | Source inspected; browser editing was not tested. There is a UI/server mismatch: removing a source row or replacing its product clears/omits its source reference, while the service requires every original quotation item exactly once. Those edits are rejected on save. |
| Order save | Yes. The form has a Save order action/F5 and submits the conversion POST. | Prior isolated suite passed, including the interactive conversion path; not browser-tested. |
| Print | Yes. The order-entry toolbar opens a print/preview modal; the order detail template also has a Print control. | Source inspected only; not browser-tested. |
| Share | Yes. The print modal exposes WhatsApp, Email, and SMS actions, backed by browser URL/deep-link handlers. | Source inspected only; not browser-tested. |
| Explicit Skip | **No.** No Skip action was found. Escape/Back is present, but it is not an explicit Skip workflow and its behavior was not treated as equivalent. | Not verified as an implemented Skip action. |
| Return to order detail without another conversion | Yes for an already-converted quotation: the GET path redirects to its linked order; the conversion service returns the consistent existing order on retry, and the prior isolated suite tested idempotency. A successful first save redirects to that order’s detail page. | Source inspected and service retry tested; the already-converted GET route was not separately browser-tested. |

No browser session or production UI workflow was exercised during this audit.

## D. Downstream dependency for Batch C

The SalesVoucher prefill copies order item quantity, rate, tax, warehouse, and source-order-item reference. Voucher calculation uses quantity × rate plus tax; it does not apply the quotation-derived `OrderItem.discount_amount`. Therefore, quotation line discounts can be lost when an order is invoiced through this prefill path.

**Required Batch C audit item:** define and test how per-line order discounts flow into SalesVoucher line values and voucher totals, including partial invoicing and tax calculation. Do not treat the current conversion discount as faithfully propagated downstream. No invoice, voucher, payment, or ledger code was changed in this closure audit.

## E. Deployment blockers and Batch C boundary

- Determine the provenance of the modified `db.sqlite3` without altering it.
- Obtain approval for a separate, controlled duplicate-reference investigation against the intended deployment database. Its duplicate status is currently **unknown**.
- Confirm the deployment database engine supports and enforces the conditional unique constraint. The isolated test evidence covers SQLite only.
- If the guarded preflight finds duplicates, stop deployment and obtain an approved reconciliation policy; the migration must not be worked around or used to reconcile records.
- Decide whether an explicit Skip workflow is required and, if so, verify it in a separate approved scope.
- Carry the SalesVoucher line-discount propagation issue into Batch C as a required audit item.
- This report does not authorize deployment and does not start Batch C.

## Exact commands executed

Commands used for the current audit (all from the repository root unless shown otherwise):

```powershell
git status --short
git ls-files --stage -- db.sqlite3
git check-ignore -v db.sqlite3
git --no-pager log --oneline --all -- db.sqlite3
git diff --summary -- db.sqlite3
```

Current audit source searches:

```powershell
rg -n "Skip|skip|Share|share|Print|print|order_detail|submit_action|quotation_id|source_quotation_item_id" commerce/templates/commerce/add_order_smooth.html commerce/templates/commerce/order_detail.html static/js/add_order_pc_busy.js
rg -n "source_order_item|discount_amount|tax_percent|rate|initial_items|SalesVoucherItem" commerce/views.py commerce/models.py
```

Prior Batch B validation, as recorded in `BILLENTRA_BATCH_B_COMPLETION_REPORT.md` (not rerun against the active database):

```powershell
py -3.11 manage.py test commerce.tests_quotation_order_conversion --settings=khatapro.test_settings -v 1
py -3.11 manage.py makemigrations commerce --check --dry-run --settings=khatapro.test_settings
```

## Modification confirmation

**No source code or database was modified for this closure audit.** Only this requested audit report was created. No active database migration or query was executed.
