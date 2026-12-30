# Batch A — Canonical Transaction Architecture and Migration Strategy

**Approval scope:** canonical document selection and immutable journal/reversal foundation only. No quotation/order UI, invoice/payment workflow, or print/share flow is changed in this batch.

## Canonical selection

| Domain | Decision | Evidence / compatibility impact |
| --- | --- | --- |
| ERP sales document | `commerce.Quotation` → `commerce.Order` → `commerce.Invoice` → `commerce.Payment` | This is the sole inspected path with quotation conversion, order items, invoice/payment templates, and ledger post-save hooks. It becomes the canonical path for new guided ERP work. |
| Purchase document | `procurement` workflow with `commerce.Order(order_type=PURCHASE)` | Existing PR/RFQ/PO/GRN services already target commerce purchase orders. No replacement model is introduced. |
| Accounting | `ledger.LedgerTransaction` + `LedgerEntry` + `StockLedger` | Existing balanced journal structures and posting service are reused. Batch A adds immutable posting evidence/reversal records only. |
| `orders.Order` | Legacy POS/API fulfilment bounded context | It remains intact; no data migration, deletion, or redirect occurs. A future adapter/timeline phase must map it explicitly rather than treating it as ERP sales order data. |
| `billing.Order` / `billing.Payment` | Legacy subscription/commerce billing bounded context | It remains intact; it is not selected as the ERP sales/purchase source because it lacks quotation/invoice/ledger traceability. |

## Additive migration strategy

New additive ledger tables only:

1. `ImmutableJournalPosting`: one immutable evidence row for a journal header, carrying a SHA-256 fingerprint of exact header/line data and canonical source identity.
2. `JournalReversal`: one explicit reversal relationship from the original immutable transaction to an immutable reversing journal transaction.

No existing field is removed, altered, renamed, backfilled, or copied. Existing `LedgerTransaction`, `LedgerEntry`, source documents, and historical financial data remain untouched. The migration must be tested only in a fresh disposable SQLite database. It is **not** to be applied to `db.sqlite3`.

## Compatibility rules

- Existing legacy `sync_gl_transaction()` remains for legacy callers and has no automatic history migration.
- New `post_immutable_gl_transaction()` is fail-closed: an existing legacy/mismatched posting cannot be silently updated.
- New reversal creates a balancing inverse journal and retains the original journal/entries.
- Source document deletion is blocked only where it would cascade-delete an immutable journal. Existing non-immutable historical records retain current compatibility behaviour.
- Existing document routes and payment/order models are not changed.

## Data safety acceptance prerequisites

- Active database stays untouched.
- Isolated DB path must differ from active `db.sqlite3`.
- Fresh migration must create only the two new ledger tables/indexes/constraints.
- Tests must prove idempotent retry, mismatch rejection, balance enforcement, reversal linkage, immutable source protection, stock-evidence preservation, and owner isolation.
