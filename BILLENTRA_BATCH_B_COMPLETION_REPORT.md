# BILLENTRA Batch B — Quotation-to-Order Completion Report

## Status

The canonical conversion implementation and isolated validation are complete. Deployment remains gated: the active database was not opened, so its historical quotation/order duplicates have not been checked. The guarded migration will stop before applying the uniqueness constraint if it finds duplicate quotation references; do not reconcile such records automatically.

## Implemented behavior

- Interactive and admin conversion use `commerce.services.quotations.convert_quotation_to_order`.
- Conversion locks the quotation and source lines, accepts only approved and non-expired quotations, and records the converted order, actor, timestamp, and audit event in one transaction.
- Repeated conversion returns the already-linked order only when the quotation/order references are consistent. The database constraint prevents a second order; ambiguous existing links raise an error.
- Every source quotation item must appear exactly once. Source-line product and tax are retained; quantity, rate, discount, warehouse, product description/name/unit, and original line total are copied or snapshotted. Added order lines must use products belonging to the quotation tenant.
- Order discounts and taxes are calculated per line. Quotation-linked orders use that calculation path without changing the existing standalone-order total path.
- The source quotation items are not edited when the order is changed. Conversion intentionally updates the quotation status and conversion audit fields.
- Tenant ownership is resolved from the party/business owner. The actor must belong to that tenant and pass the existing `create_order` permission check. Party changes are rejected.
- Warehouses are global in the current schema (no owner/company field); conversion validates that referenced warehouses exist, but cannot apply tenant-specific warehouse isolation.
- Interactive conversion redirects to the existing order detail page. The current print action remains available; no new share workflow was added.

## Batch B files changed

- `commerce/services/quotations.py`
- `commerce/models.py`
- `commerce/views.py`
- `commerce/admin.py`
- `commerce/forms.py`
- `commerce/templates/commerce/quotation_create.html`
- `commerce/templates/commerce/add_order_smooth.html`
- `static/js/add_order_pc_busy.js`
- `commerce/migrations/0031_orderitem_source_description_and_more.py`
- `commerce/migrations/0032_orderitem_conversion_line_snapshots.py`
- `commerce/tests_quotation_order_conversion.py`

The migration preflight reports duplicate quotation IDs/counts (bounded to 20 sample references) and aborts without reconciling data. The additive snapshot migration preserves existing values with safe defaults.

## Protected scope and remaining risk

- No Batch B edits were made to `orders/`, `billing/`, `payments/`, or the Batch A ledger work. Existing worktree modifications in those areas were preserved.
- The manual standalone order POST path remains separate from quotation conversion.
- The existing SalesVoucher prefill uses the order item rate and tax but does not apply the new per-line quotation discount. Invoice/voucher/payment flows were not modified; verify this downstream behavior before relying on converted-order discounts in vouchers.
- The active `db.sqlite3` and production records were not opened or queried. The migration must be run only after the deployment preflight completes successfully; if it reports duplicates, stop and obtain a separate reconciliation policy.
- Final `git status` reports `db.sqlite3` as modified. This task did not open, query, or edit that file, so the origin of its modified state is unknown; it was left untouched.

## Validation

- `py -3.11 manage.py test commerce.tests_quotation_order_conversion --settings=khatapro.test_settings -v 1`: **18 tests passed**. The test runner applied the migrations to the isolated SQLite test database; the configured active database was not used.
- The focused tests cover mixed per-line tax/discount and totals, source snapshots and quotation immutability, duplicate conversion, tenant and actor permissions, warehouse policy, rollback, unique constraint enforcement, duplicate-preflight failure, interactive subuser conversion, and the standalone manual-order POST path.
- `py -3.11 manage.py makemigrations commerce --check --dry-run --settings=khatapro.test_settings`: **No changes detected**.
- Python syntax checks and `node --check static/js/add_order_pc_busy.js`: **passed**.
- `git diff --check` passed for the service, view, admin, forms, test, template, and JavaScript changes. The broader modified `commerce/models.py` diff reports one trailing blank line at EOF; it was left untouched because it is outside the conversion hunks.

The active database duplicate status remains **unknown**, not passed. Run the guarded migration only in the approved deployment workflow; if the preflight raises, stop and request a separate reconciliation policy.
