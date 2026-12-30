# Master Transaction Workflow — Phases 1–2 Audit and Gap Analysis

**Status: AUDITED / PENDING APPROVAL.** This report is static code and route inspection only. It does not claim runtime behaviour, record counts, browser behaviour, database migration state, or end-to-end financial correctness.

## Existing dependency map

```text
commerce.Quotation --(quotation FK / conversion service)--> commerce.Order
commerce.Order --(OneToOne)--> commerce.Invoice --(ForeignKey)--> commerce.Payment
commerce.Invoice / Payment --(post-save signal)--> ledger.LedgerTransaction + LedgerEntry
commerce.Invoice --(posting service)--> ledger.StockLedger

procurement.PurchaseRequisition --> commerce.Order(order_type=PURCHASE)
procurement.GoodsReceiptNote --> three-way matching / financial posting paths
ledger.ReturnNote --> credit/debit-note posting and stock ledger
```

## Reuse matrix

| Workflow area | Evidence | Status | Finding |
| --- | --- | --- | --- |
| Quotation creation, line pricing, numbering, audit log | `commerce.models.Quotation`, `QuotationItem`, `QuotationAuditLog`; `QuotationCreateView` | PARTIALLY_WORKING | Tenant party/product checks and atomic creation exist. The UI flow and full lifecycle require runtime evidence. |
| Quotation to order | `commerce/services/quotations.py`; `commerce/views.py` conversion paths; `Order.quotation` | PARTIALLY_WORKING | Row locking and one converted-order reference exist; model design permits only one conversion from a quotation. |
| Sales order editing/totals | `commerce.Order`, `OrderItem`, sales order templates/routes | PARTIALLY_WORKING | Totals/discount/tax logic exists. Separate `orders.Order` introduces duplicate domain ownership. |
| Order to invoice | `commerce.Invoice.order = OneToOneField(Order)` | BROKEN for required partial/multiple invoicing | One-to-one structurally prevents multiple invoices against one order and does not retain per-line invoice quantities/snapshots. |
| Direct invoice creation | `commerce:add_invoice`, `commerce.Invoice` | PARTIALLY_WORKING | Existing routes/views exist; direct-invoice and posting consistency require isolated tests. |
| Customer payment/receipt | `commerce.Payment.invoice = ForeignKey`, payment routes, `ledger.services.receipts` | PARTIALLY_WORKING | Multiple payments per invoice are structurally possible; no allocation model was found for one receipt across multiple invoices, advance/excess receipts, or immutable reversal relationship. |
| Voucher/GL posting | `ledger.services.posting.sync_gl_transaction`, `LedgerTransaction`, `LedgerEntry` | PARTIALLY_WORKING / DATA_INTEGRITY_RISK | Balanced line validation and idempotency key-by-document exist, but sync replaces entries and delete signals physically remove posts. |
| Customer/supplier ledger | `LedgerAccount`, `LedgerEntry.party`, reporting/receipt service | PARTIALLY_WORKING | Party sub-ledger and double-entry model exist; document allocation/reconciliation needs test evidence. |
| Credit/debit note and returns | `ledger.ReturnNote`, note routes/views, `post_return_note` | PARTIALLY_WORKING | Separate note paths exist, but allocation to invoice outstanding and statutory/commercial distinction need a complete audit/test. |
| Delivery challan | `commerce.DeliveryChallan`, items, issue/cancel/print routes | PARTIALLY_WORKING | Tenant-filtered CRUD and lifecycle endpoints exist; invoice quantity linkage needs verification. |
| Purchase PO/GRN | `procurement` services/models/routes | PARTIALLY_WORKING | Requisition-to-PO allocation guards and GRN/three-way matching UI exist. Purchase invoice, supplier payment allocation, return chain require dedicated integration audit. |
| Stock movements | `ledger.StockLedger`, `sync_stock_ledger` | PARTIALLY_WORKING / DATA_INTEGRITY_RISK | Unique ref-line/product/movement constraint exists; posting service deletes/recreates a source document's stock lines. |
| PDF/print | Commerce print/PDF templates and document-specific routes | PARTIALLY_WORKING | Categories have routes/templates; full template resolver/category isolation and sharing were not runtime verified. |
| Share/email/WhatsApp | `whatsapp/*`, commerce templates, utility callers | NEEDS_MANUAL_VERIFICATION / SECURITY_RISK | External paths exist; they must not be exercised until test-only fail-closed guard is validated. |

## Root causes and priority risks

### P0 — Immutable-accounting requirement conflicts with current posting/delete design

Evidence:

- `ledger/services/posting.py::sync_gl_transaction()` updates an existing ledger transaction and deletes/recreates `LedgerEntry` lines.
- `ledger/services/posting.py::void_gl_transaction()` deletes the posted transaction.
- `ledger/signals.py` deletes GL and/or stock records on deletion of invoice, payment, journal voucher, and return-note source records.

Impact: posted audit history is mutable/deletable, contrary to the requested immutable journal/reversal policy. It can impair traceability and reconciliation.

Required correction: define an explicit posting-state lifecycle. Posted records must be locked; corrections must create reversing/adjusting vouchers linked to the source/reversed post, never delete financial evidence. Do not change this before isolated migration/data-compatibility design is approved.

### P0 — Invoice model cannot implement partial/multiple-invoice requirement

Evidence: `commerce.Invoice.order` is a `OneToOneField`; invoice has only a scalar `amount`, no invoice-line model, no source-order-line allocation, and no `invoiced_qty` snapshot at invoice-line level.

Impact: a single order cannot be partially invoiced or have multiple invoices while retaining final order item history.

Required correction: introduce a compatible invoice-line/allocation layer and replace the one-to-one relationship through an additive migration/compatibility bridge only after data audit. Avoid direct schema replacement.

### P0 — Duplicate document domains create incompatible workflow paths

Evidence: `commerce.models.Order`, `orders.models.Order`, and `billing.models.Order` all exist, while procurement also uses `commerce.Order(order_type=PURCHASE)`.

Impact: it is unsafe to assume a conversion, permission, tax, stock, or accounting action operates on the same order system.

Required correction: select one canonical transaction-document path for the guided workflow (likely commerce + ledger after evidence), create an adapter/timeline resolver for legacy paths, and prohibit new parallel document models.

### P1 — Payment allocation is insufficiently modeled

Evidence: `commerce.Payment` belongs to one invoice. Multiple invoice allocation, advance/unallocated receipt, credit application, excess-receipt handling, and explicit reversal linkage are not represented by a dedicated allocation model.

Impact: reliable partial/combined settlement and outstanding calculation cannot be demonstrated.

Required correction: audit existing khata/payment allocation models before proposing an additive allocation ledger. Retain existing `Payment` references during transition.

### P1 — Quote-to-order is one-to-one despite target policy ambiguity

Evidence: `Quotation.converted_order` is a single FK and the conversion service checks it to prevent a duplicate conversion.

Impact: this prevents multiple orders from one quote. That is safe by default, but must be declared business policy; if multiple conversions are required, a conversion/allocation entity is needed.

### P1 — Tenant model is owner-centric and inconsistent

Evidence: commerce commonly scopes `party__owner=request.user`, while RCS work has a distinct `platform_identity.Tenant` ownership model. Some warehouse lookups are not owner-filtered in quotation views.

Impact: cross-company authorization must be proven per workflow and cannot be assumed from authentication.

Required correction: document authoritative tenancy for financial documents and enforce consistent query/service guards before cross-module workflow work.

### P1 — Print/share has no proven workflow-state contract

Evidence: document-specific print/PDF routes exist, but no shared next-step/workflow-resume model was identified in the inspected transaction files.

Impact: print/share can be coupled accidentally to conversion paths, and restart/back navigation may duplicate documents.

Required correction: reuse or create a non-financial workflow-progress record keyed by source document and actor, with idempotent transitions; printing/sharing must be telemetry/status only.

## Required regression coverage (not executed)

1. Quote with three lines → final order mutation → source quote unchanged.
2. Order line allocation across multiple invoices; over-invoicing rejection.
3. Invoice posting produces balanced immutable voucher and exactly one stock effect.
4. Partial/full/multi-invoice payments; cross-invoice allocation; overpayment/advance policy.
5. Reversal creates linked reversal, retains original post, updates outstanding once.
6. Credit/debit notes adjust only valid source document/allocation.
7. PO → GRN → purchase invoice → supplier payment chain including partial quantities.
8. Cross-owner/company denial across every relation and print/share endpoint.
9. Duplicate-click/concurrent-idempotency/refresh/back-navigation tests.
10. PDF/print/share failure does not alter document completion or posting.

## Explicit audit limitations

The active SQLite database remains locked by PID 17616. No data counts, schema recorder inspection, migrations, test commands, Python imports, or browser checks were run. Therefore all runtime-dependent areas are PENDING_MANUAL_VERIFICATION.
