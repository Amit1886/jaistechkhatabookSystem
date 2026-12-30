# STEP 11 — EXISTING ARCHITECTURE MAP (REUSE-FIRST AUDIT)

**Project:** JaisTech ERP / Billentra  
**Branch:** `phase2-design-production`  
**HEAD Commit:** `b05a93ef8d6acca6162723ca9bbe6fb4961427f2`  
**Scope:** Strict Read-Only Architecture Mapping for Step 11 — Supplier Invoice & Matching  
**Roadmap Constraint:** Steps 1–10 accepted and preserved; Steps 12–16 remain locked.  

---

## 1. Reuse-First Mandate & Guiding Principle

Before introducing any new table, service, or screen for Step 11 (**Supplier Invoice & Matching**), this map inventories every authoritative model, service, view, URL, template, signal, permission gate, and dashboard widget already present in the codebase.

**Core Finding:** Billentra **already contains** substantial Step 11 domain primitives (`PurchaseInvoice`, `PurchaseItem`, `InvoiceSource`, `PurchaseDraft`, `ThreeWayMatch`, `MatchDiscrepancy`), Step 9–10 upstream procurement primitives (`Order`, `OrderItem`, `GoodsReceiptNote`, `GoodsReceiptItem`, `ProductBatch`), downstream payable/return primitives (`SupplierPayment`, `ReturnNote`, `LedgerTransaction`), and AR-CSSPS capture APIs. However, these components were built across separate milestones and are **not wired into one cohesive, simple, tenant-safe, accountant-free end-to-end flow**.

---

## 2. Authoritative Domain Architecture Inventory

### A. Business / Tenant Root & Identity Layer
| Component | Authoritative Path & Symbol | Purpose & Current Behavior | Step 11 Reuse Strategy |
|---|---|---|---|
| **Tenant Root Resolver** | `procurement/views_grn_workflow.py` (`_get_owner`) | Resolves `getattr(request.user, "owner", None) or request.user`. | Standardize into shared helper across all Step 11 UI views & APIs (fixing `owner=request.user` inconsistency in `automation_api_views.py`). |
| **Document Numbering** | `core/services/identity_service.py` (`CentralIdentityService.generate_next_code`) | Atomic sequence generator used by `Order` (`ORD`), `GoodsReceiptNote` (`GRN`), `ThreeWayMatch` (`MATCH`), `Invoice` (`INV`), `Party`. | Reuse for internal Bill Reference IDs (e.g., `SINV` / `BILL`), keeping external `supplier_bill_no` separate. |
| **User Roles** | `accounts/roles.py` (`Role`: `USER=10, AGENT=20, ADMIN=30, SUPER_ADMIN=40`, `can_view`, `can_edit`, `can_delete`) | Legacy/baseline role check; note `get_user_role` defaults ungrouped active non-staff users to `Role.ADMIN`. | Combine with APGS + ABAC rather than relying solely on role fallback. |
| **Granular Permissions (APGS)** | `saas/utils/apgs.py` (`user_has_permission`, `ensure_user_permission_overrides`) | Hierarchical permission nodes (`allow` / `deny` / `none`). | Register dedicated Step 11 permission nodes (entry, match, exception approve, post ledger, view portal bills). |
| **Policy Layer (ABAC)** | `enterprise_control/abac_service.py` (`get_effective_abac_decision`) & `rbac_service.py` | Evaluates attribute rules (`ABACRule`) on top of RBAC/APGS (e.g., value thresholds, branch/warehouse scope). | Enforce ABAC restrictions on exception approval value limits and financial posting. |

### B. Supplier Master (`khataapp.Party` + `procurement` Extensions)
| Component | Authoritative Path & Symbol | Fields / Capabilities Verified | Gaps / Notes |
|---|---|---|---|
| **Supplier Identity** | `khataapp/models.py` (`Party`) | Canonical supplier/customer master (`owner`, `party_type='supplier'`, GST/phone/credit period, opening balance). | Reuse directly; do **not** create a separate supplier table. |
| **Catalog & Slabs** | `procurement/models.py` (`SupplierProduct`, `SupplierProductPriceSlab`, `SupplierPriceHistory`) | Supplier-specific SKUs, slab pricing, MOQ, historical rates, `SupplierPriceAlert`. | Reuse for automatic rate verification and alias matching during bill entry. |
| **Ratings & API** | `procurement/models.py` (`SupplierRating`, `SupplierAPIConnection`, `SupplierTemplate`, `SupplierProductAlias`) | OCR/supplier templates, raw-name-to-product alias mapping, supplier EDI/API tokens. | Reuse `SupplierProductAlias` to auto-map supplier bill line names to internal `Product`. |
| **Supplier Portal** | `portal/views.py` (`supplier_dashboard`, `supplier_purchases_dashboard`, `supplier_billing_dashboard`) | Scoped via `@portal_login_required(role=PortalUser.Role.SUPPLIER)` using `portal_user.owner` + `portal_user.party`. | Currently reads `commerce.Invoice(order__order_type__iexact="purchase")` instead of `procurement.PurchaseInvoice` + `ThreeWayMatch`. |

### C. Purchase Order (Step 9)
| Component | Authoritative Path & Symbol | Fields / Capabilities Verified | Gaps / Notes |
|---|---|---|---|
| **PO Header & Items** | `commerce/models.py` (`Order` with `order_type="PURCHASE"`, `OrderItem`) | `owner`, `party`, `warehouse`, `invoice_number` (stores PO number `ORD-...`), `status`, `due_amount`, `payment_due_date`, `discount_type/value/amount`, `tax_percent/tax_amount`, `bill_sundry`. | `invoice_number` on `commerce.Order` holds PO reference (confusing label for users); `OrderItem` has `qty`, `price`, `gst_rate`/item taxes. |
| **PO Service** | `procurement/purchase_order_service.py` (`PurchaseOrderService`) | `convert_requisition_to_po`, `create_manual_po`, Tiered Approvals (`50,000` / `250,000`) with SoD (`approve_purchase_order` blocks creator self-approval), portal acknowledgment (`supplier_acknowledge_po`), schedule proposals, clarifications. | Clean SoD pattern to mirror in Step 11 exception & bill approvals. |
| **PO Detail UI** | `procurement/templates/procurement/po_detail.html` | Shows vendor, warehouse, approval form, supplier acknowledgment badge, obligation (`due_amount`). | Missing linked GRN receipts, linked Supplier Bills, 3-way match status, and payment settlement trace on PO page. |

### D. Goods Receipt & Stock Intake (Step 10)
| Component | Authoritative Path & Symbol | Fields / Capabilities Verified | Gaps / Notes |
|---|---|---|---|
| **GRN & Batches** | `procurement/models.py` (`GoodsReceiptNote`, `GoodsReceiptItem`, `ProductBatch`) | GRN states (`draft`, `submitted`, `inspected`, `accepted`, `partially_accepted`, `rejected`); line counts (`ordered_qty`, `received_qty`, `accepted_qty`, `rejected_qty`, `damaged_qty`, `hold_qty`, `batch_number`, `expiry_date`); landed cost fields. | Solid warehouse intake foundation. `db.sqlite3` holds 23 GRNs and 34 `ProductBatch` rows. |
| **GRN Service** | `procurement/grn_workflow_service.py` (`GoodsReceiptWorkflowService`, `ProductBatchService`) | `create_grn`, `record_inspection`, `accept_grn` -> creates/updates `ProductBatch`, `warehouse.Stock`, and calls `ledger.services.posting.sync_stock_ledger` (IN movement). Zero GL entry posted at GRN stage. | `GoodsReceiptNote` and `PurchaseInvoice` have **no direct ForeignKey or M2M link**; linking happens only indirectly when `ThreeWayMatch` is created. |
| **GRN Detail UI** | `procurement/templates/procurement/grn_detail.html` | Shows `PO #{{ grn.purchase_order_id }}` (raw PK!), QA Inspection button, Accept & Post Stock (`confirm(...)` popup), and "Proceed to 3-Way Match" CTA. | Uses raw `PO #id` instead of `grn.purchase_order.invoice_number`; no clear status showing whether Supplier Bill has arrived or been matched. |

### E. Supplier Invoice & Capture Pipeline (Step 11 Core — Existing Partial Implementation)
| Component | Authoritative Path & Symbol | Verified Reality in Codebase & DB | Critical Findings |
|---|---|---|---|
| **Invoice Header** | `procurement/models.py:644` (`PurchaseInvoice`, table `purchase_invoices`) | Fields: `owner`, `supplier`, `invoice_number`, `invoice_date`, `invoice_total`, `source` (OneToOne `InvoiceSource`), `draft` (OneToOne `PurchaseDraft`), `order` (FK `commerce.Order`), `status` (`draft, duplicate, posted, failed`), `metadata`, `error`. **DB count: 5 rows.** | **No UI views or URLs in `procurement/urls.py`!** Missing: `purchase_order`/`grns` clear FK/M2M, `due_date`, `subtotal_amount`, `tax_amount`, `discount_amount`, `freight_charges`, `attachment` FileField (direct upload), `currency`/`gst_mode`, `created_by`/`approved_by`, and unique constraint on `(owner, supplier, invoice_number)`. `grn_workflow_service.py:840` sets `invoice.status = "approved"`, which is **not** in `PurchaseInvoice.Status.choices`! |
| **Invoice Lines** | `procurement/models.py:712` (`PurchaseItem`, table `purchase_items`) | Fields: `purchase_invoice`, `product`, `raw_name`, `qty`, `unit`, `rate`, `gst_rate`, `amount`. **DB count: 5 rows.** | Missing `hsn_code`, `discount_amount`, `tax_amount`, `cgst/sgst/igst`, `po_item` FK, `grn_item` FK, `batch` FK. |
| **Multi-Channel Capture** | `procurement/models.py` (`InvoiceSource`, `PurchaseDraft`, `PurchaseDraftItem`, `AITrainingLog`) & `procurement/automation_engine.py` | Supports `ocr_scan, whatsapp, email, portal, voice, excel, pdf, api, manual` (`InvoiceSource`), AI matching & duplicate check (`detect_duplicate_purchase_invoice`), `process_purchase_draft`, `approve_purchase_draft`. | `approve_purchase_draft` immediately creates `commerce.Order` + `commerce.Invoice` + `PurchaseInvoice(status="posted")` **without going through GRN QC or Three-Way Match**, and `commerce.Invoice` triggers `ledger/signals.py:gl_post_invoice` (`post_invoice`) automatically — **causing a double-GL-posting hazard** if Three-Way Match also posts! |
| **Automation APIs** | `procurement/automation_api_views.py` & `procurement/urls.py` | APIs for `PurchaseDraftListAPI`, `PurchaseDraftRetrieveAPI`, `PurchaseDraftProcessAPI`, `PurchaseDraftApproveAPI`, `PurchaseCaptureOCRUploadAPI`, `PurchaseCaptureJsonAPI`, `SupplierAPIIngestInvoiceAPI`. | `PurchaseDraftRetrieveAPI` line 77 raises `permissions.PermissionDenied` (invalid DRF attribute — guarantees HTTP 500 on cross-tenant retrieve!). Uses `request.user` directly rather than tenant root `_get_owner`. |

### F. Three-Way Match & Exception Engine (Existing Partial Implementation)
| Component | Authoritative Path & Symbol | Verified Reality in Codebase & DB | Critical Findings |
|---|---|---|---|
| **Match Models** | `procurement/models.py` (`ThreeWayMatch` table `procurement_three_way_matches` [5 rows], `MatchDiscrepancy` [3 rows]) | Links `purchase_order`, `goods_receipt`, `purchase_invoice`, `ledger_transaction`; tracks `po_total`, `grn_landed_total`, `invoice_total`, `price_variance`, `quantity_variance`, `tax_variance`, `net_variance`, `is_exception_approved`, `resolved_by`, `resolution_notes`, `is_posted`, `posted_at`, `posted_by`. | **Single PO + Single GRN + Single Invoice only** (`OneToOne` / single FKs; cannot match 1 PO -> multiple GRNs -> 1 or more bills, or 1 consolidated bill -> multiple POs/GRNs). |
| **Matching Service** | `procurement/grn_workflow_service.py:540-843` (`ThreeWayMatchingService`) | `PRICE_TOLERANCE_PERCENT = Decimal("0.02")` (2%), `QTY_TOLERANCE_PERCENT = Decimal("0.00")` (0%). Methods: `perform_match`, `resolve_exception`, `approve_and_post_financials`. | **Defect 1:** GST/tax variance is NOT compared (`INV-SUPP-TAX-ERR` in DB with `amount=7080`, `gst_rate=18` vs PO `6000` scored `status='matched'` with 0 discrepancies!). **Defect 2:** Only checks over-billing qty, ignores under-billing, extra items not on PO, missing PO items, freight/discount mismatches, and duplicate line products (`filter(...).first()`). **Defect 3:** No SoD check on `resolve_exception` or `approve_and_post_financials`. |
| **Matching UI Views & Routes** | `procurement/views_grn_workflow.py:390-540` & `procurement/urls.py:56-63` | Routes: `matching/`, `matching/perform/`, `matching/<int:match_id>/`, `matching/<int:match_id>/resolve/`, `matching/<int:match_id>/post-financials/`, `matching/exceptions/`, `matching/posting-history/`. | Uses `@login_required` ONLY (no APGS/ABAC/role guards). Catches exceptions and displays raw `str(ex)`. Completely hidden from sidebar navigation (`enterprise_navigation.py`)! |
| **Matching Templates** | `three_way_match_dashboard.html`, `match_detail.html`, `exception_queue.html`, `posting_history.html` | Functional Bootstrap/DS-System UI tables & modals. | Heavy accounting jargon ("Three-Way Reconciliation", "Physical Landed Value", "GL Voucher"), raw PKs (`PO #481`, `Voucher #id`), 0% Hindi/Hinglish text, native `confirm(...)` popups, no bill upload/preview, no traceability breadcrumb. |

### G. Accounting, Debit/Credit Notes, Payables & Dashboard Hub
| Component | Authoritative Path & Symbol | Verified Reality in Codebase | Integration Gaps |
|---|---|---|---|
| **GL Posting Service** | `ledger/services/posting.py` (`sync_gl_transaction`, `post_invoice`, `post_supplier_payment`, `post_return_note`, `get_or_create_party_account`, `get_or_create_gst_account`) | Enforces `FinancialPeriod.CloseStatus.CLOSED` block, balanced debit == credit validation, atomic `LedgerTransaction` uniqueness per `(owner, voucher_type, reference_type, reference_id)`. | `ThreeWayMatchingService.approve_and_post_financials` posts `PURCHASE_INVOICE` referencing `"procurement.PurchaseInvoice"`, while `ledger/signals.py:gl_post_invoice` posts `PURCHASE_INVOICE` referencing `"commerce.Invoice"`. Must unify or gate cleanly so a purchase never posts twice! Also `get_or_create_gst_account(owner, "input", None)` omits rate splits. |
| **Purchase Return / Debit Note** | `ledger/models.py:478` (`ReturnNote`, `NoteType.DEBIT`) & `ledger/services/posting.py:post_return_note` | Exists for purchase returns (reverses `PURCHASE` + `INPUT_GST` + `StockLedger` OUT). | `ReturnNote.invoice` FK points ONLY to `commerce.Invoice` (`ledger/models.py:501`), NOT `procurement.PurchaseInvoice`, and blindly removes stock even if a Debit Note is a **rate-difference** or **rejected-at-dock** adjustment where accepted stock was never added! |
| **Supplier Payables & Payments** | `khataapp/models.py:707` (`SupplierPayment`, `SupplierAdvanceAdjustment`, `SupplierAdvanceRefund`) & `khataapp/services/advanced_supplier_payment_service.py` | Mature disbursement engine supporting Cash/Bank/UPI/Cheque clearing, advance knock-offs (`SupplierAdvanceAdjustment`), and GL sync via `post_supplier_payment`. | Works solely against `commerce.Order` (`due_amount`, `payment_due_date`) — **zero link to `procurement.PurchaseInvoice` or `ThreeWayMatch.is_posted`**! Result: users can accidentally pay a disputed/unmatched bill or miss bill-by-bill settled status. |
| **Sidebar Navigation** | `core/templatetags/enterprise_navigation.py:56-75` | Lists Supplier Directory, Products, RFQs, Requisitions, POs, GRNs, Batches, Reorder, Replenishment, and Supplier Payables. | **Completely omits** Supplier Bills/Invoices, Bill Matching (`three_way_match_dashboard`), and Mismatch Queue (`exception_queue`). |
| **Main Dashboard Hub** | `accounts/templates/accounts/dashboard.html:1220-1520` (`#procurement-supplier-master-hub`) | Displays 8-step bar (`1. Supplier Master -> ... -> 8. Stock Posted`) + sub-tabs (`Overview`, `Reorder`, `Rates & Requisitions`, `Orders & GRN`). | Lifecycle bar **stops at Step 8 ("Stock Posted")** — omits Step 9 (Supplier Bill / Bill Check), Step 10 (Exception Resolution), and Step 11 (Ready for Payment / Paid)! |

---

## 3. Authoritative End-to-End Object Graph (Current vs Required)

```text
CURRENT BROKEN / SPLIT GRAPH:
  Party (Supplier)
     ├──> commerce.Order (PURCHASE) ──> GoodsReceiptNote ──> GoodsReceiptItem ──> ProductBatch ──> Stock & StockLedger
     │         │                              │                                                           (No GL)
     │         ├──> commerce.Invoice ─────────┼──(signal: post_invoice GL)                                    │
     │         └──> khataapp.SupplierPayment  │   [BYPASSES GRN/3-WAY MATCH!]                                 │
     │                                        ▼                                                               │
     └──> InvoiceSource -> PurchaseDraft -> procurement.PurchaseInvoice ──> ThreeWayMatch ──> LedgerTransaction
                                                    │                    (single PO + single GRN)   (reference=PurchaseInvoice)
                                                    └── [NO UI TO CREATE/LIST/VIEW; WRONG TAX MATCHING]

TARGET UNIFIED REUSE-FIRST GRAPH (STEP 11):
  Business (Owner/Tenant)
     └──> Party (Supplier)
             ├──> Order (PO) ──> GoodsReceiptNote(s) ──> ProductBatch & Warehouse Stock (StockLedger IN)
             │       │                │
             │       └──────┬─────────┘
             │              ▼
             └──> PurchaseInvoice (Supplier Bill + Attachment + Line Links to POItem/GRNItem)
                     │
                     ▼
                  ThreeWayMatch (Multi-GRN / Line-Level Qty + Rate + GST + Freight + Discount Check)
                     ├── Clean Match / Approved Exception ──> Single Authoritative GL Posting (LedgerTransaction)
                     │                                            └── Updates Supplier Payable & Unlocks Bill Settlement
                     ├── Return / Shortage / Rate Diff ───────> Debit Note / Adjustment Link (ReturnNote or PurchaseAdjustment)
                     └── Payment Ready ───────────────────────> SupplierPayment (Allocated to Approved PurchaseInvoice)
```
