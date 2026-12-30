# Master Transaction Workflow — Phase 0 Baseline

**Audit state: AUDITED (static/read-only only).**

## Repository safety baseline

- Repository root: `C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem`
- Branch: `phase2-design-production`
- HEAD: `fa15a2434c66e06d0ce858ef89fb39a211cdc637`
- Working-tree short-status count: 2,022 at baseline. It is materially dirty and includes previous user work, untracked applications/reports, and prior Batch 3 work. Nothing was reset, stashed, cleaned, checked out, or deleted.

## Runtime and database

- Settings configuration: `khatapro/settings.py` selects `DATABASE_URL` when set; otherwise selects SQLite using `SQLITE_PATH`, desktop data directory, or the project/default data path.
- Active database inspection, record counts, migration-recorder state, SHA-256, and integrity check: **BLOCKED**. Previous Windows Restart Manager evidence identifies PID 17616 as holding the active `db.sqlite3`; this audit did not open it.
- Python/Django version: **NEEDS_MANUAL_VERIFICATION**. This audit intentionally did not launch Python due the active lock and prior safety boundary.
- Test results: **NOT RUN**. No isolated test process was started.

## Relevant application inventory

| Domain | Primary existing applications / files |
| --- | --- |
| Sales quotation/order/invoice/payment | `commerce/models.py`, `commerce/views.py`, `commerce/services/quotations.py`, `commerce/urls.py` |
| API-order parallel model | `orders/models.py`, `orders/services/order_engine.py`, `orders/urls.py` |
| Payment providers/lifecycle | `payments/models.py`, `payments/services/*`, `payments/urls.py` |
| Subscription/wallet billing | `billing/*`, `wallet/*` |
| General ledger, receipt, stock, notes | `ledger/models.py`, `ledger/services/posting.py`, `ledger/services/receipts.py`, `ledger/signals.py`, `ledger/urls.py` |
| Purchase/RFQ/PO/GRN/three-way matching | `procurement/models.py`, `procurement/purchase_order_service.py`, `procurement/grn_workflow_service.py`, `procurement/urls.py` |
| Inventory/catalog/warehouse | `commerce` product/stock models, `inventory_core/*`, `products/*`, `warehouse/*` |
| Templates/PDF/print | `commerce/templates/commerce/*print*`, `*pdf*`; print routes in `commerce/urls.py`; `print_utilities/*` |

The repository contains at least 811 Python entry files matching models/views/URLs/services/forms/tests. This is an audit inventory, not proof that every module is integrated.

## Known active safety restriction

No active financial database mutation, migration, provider call, message send, or browser workflow was performed. Any DB-backed verification must wait for PID 17616 to release the active database and for a separately validated isolated test environment.
