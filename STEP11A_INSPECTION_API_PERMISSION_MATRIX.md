# STEP 11A — INSPECTION API & 24-ENTITY SECURITY PERMISSION MATRIX

**Project:** JaisTech ERP / Billentra  
**Phase:** 11A — Tenant Security, Permission Alignment & Inspection API Foundation  
**API Endpoints:**
- ERP Preview: `GET /api/inspect/preview/<entity_type>/<entity_id>/` (`name="api_inspect_preview"`)
- ERP History: `GET /api/inspect/history/<entity_type>/<entity_id>/` (`name="api_inspect_history"`)
- ERP Detail: `GET /api/inspect/detail/<entity_type>/<entity_id>/` (`name="api_inspect_detail"`)
- Portal Inspect: `GET /portal/api/inspect/<mode>/<entity_type>/<entity_id>/` (`name="portal:api_inspect"`)

*(Zero placeholder entity handlers exist; every listed `entity_type` maps to an active Django model and was exercised in `core.tests_phase11a_inspect_security` for both Tenant A `200` and Tenant B `404` across preview, history, and detail.)*

---

## 1. Entity Security Coverage Matrix

| # | `entity_type` | Authoritative Model | Authoritative Tenant Owner Filter | Required APGS / RBAC Keys (`_ENTITY_PERMS`) | Related-Object Ownership Guard | Portal Policy (`supplier` / `customer`) | Phase 11A Test Status |
|---|---|---|---|---|---|---|---|
| **1** | `supplier` | `khataapp.Party` (`party_type='supplier'`) | `owner=scoped_owner` | `suppliers_view` | Orders, GRNs, PurchaseInvoices, SupplierPayments filtered by `owner=scoped_owner` | Denied (`403`) — internal register | **VERIFIED** (`200` A / `404` B) |
| **2** | `customer` (`party`) | `khataapp.Party` (`party_type='customer'`) | `owner=scoped_owner` | `crm_view`, `billing_view`, `suppliers_view` | Orders filtered by `owner=scoped_owner` | Denied (`403`) | **VERIFIED** (`200` A / `404` B) |
| **3** | `product` | `commerce.Product` | `Q(owner=so) \| Q(owner__isnull=True, category__owner=so)` | `products_view`, `inventory_view` | Batch quantities summed strictly for `owner=scoped_owner` | Denied (`403`) | **VERIFIED** (`200` A / `404` B) |
| **4** | `purchase_order` | `commerce.Order` (`order_type='PURCHASE'`) | `owner=scoped_owner` | `purchase_orders_view`, `orders_view` | Party checked `_same_owner`; GRNs & PurchaseInvoices filtered by `owner=scoped_owner` | Supplier: Own `(owner, party)` only (`view_purchase_history`); Customer: `403` | **VERIFIED** (`200` A / `404` B + Portal) |
| **5** | `sales_order` (`order`) | `commerce.Order` (`order_type='SALE'`) | `owner=scoped_owner` | `orders_view`, `billing_view` | Party & linked docs verified `_same_owner` | Customer: Own `(owner, party)` only; Supplier: `403` | **VERIFIED** (`200` A / `404` B) |
| **6** | `purchase_requisition` | `procurement.PurchaseRequisition` | `owner=scoped_owner` | `purchase_orders_view`, `orders_view` | `_object_belongs_to_owner` on all refs | Denied (`403`) | **VERIFIED** (`200` A / `404` B) |
| **7** | `grn` | `procurement.GoodsReceiptNote` | `owner=scoped_owner` | `inventory_view`, `purchase_orders_view` | Supplier & PO refs checked `_same_owner` before emit | Supplier: Own `(owner, party)` only (`view_purchase_history`); Customer: `403` | **VERIFIED** (`200` A / `404` B) |
| **8** | `purchase_invoice` | `procurement.PurchaseInvoice` | `owner=scoped_owner` | `purchase_orders_view`, `suppliers_view`, `billing_view` | Supplier, Order & `ThreeWayMatch` scoped to `owner=scoped_owner` | Supplier: Own `(owner, party)` (`view_invoices`); no `audit_events` / `advanced_details` | **VERIFIED** (`200` A / `404` B + Portal) |
| **9** | `sales_invoice` (`invoice`) | `commerce.Invoice` | `order__owner=scoped_owner` | `billing_view`, `orders_view` | `order`, `party`, and non-deleted `payments` checked `_same_owner` | Own `(owner, party)` & order_type matching role (`view_invoices`) | **VERIFIED** (`200` A / `404` B) |
| **10** | `batch` | `procurement.ProductBatch` | `owner=scoped_owner` | `inventory_view` | `_safe_ref` recursively verifies `supplier`, `purchase_order` | Denied (`403`) | **VERIFIED** (`200` A / `404` B) |
| **11** | `warehouse` | `commerce.Warehouse` | **Derived linkage check:** requires tenant row in `StockLedger`, `GoodsReceiptNote`, `Order`, `ProductBatch`, or `ProcurementRFQ` | `inventory_view` | Batch counts & GRN history filtered strictly by `owner=scoped_owner` | Denied (`403`) | **VERIFIED** (`200` wh_a / `404` wh_b) |
| **12** | `stock_movement` | `ledger.StockLedger` | `owner=scoped_owner` | `inventory_view`, `reports_view` | `_safe_ref` validates related refs | Denied (`403`) | **VERIFIED** (`200` A / `404` B) |
| **13** | `payment` | `commerce.Payment` | `is_deleted=False`, `invoice__order__owner=scoped_owner` | `billing_view`, `orders_view` | Linked invoice verified via owner chain | Customer: Own `(owner, party)` (`view_invoices`); Supplier: `403` | **VERIFIED** (`200` A / `404` B) |
| **14** | `supplier_payment` | `khataapp.SupplierPayment` | `supplier__owner=scoped_owner` | `suppliers_view`, `supplier_advances_view` | `_safe_ref` verifies `supplier` & `order` | Supplier: Own `(owner, party)` (`view_invoices`); Customer: `403` | **VERIFIED** (`200` A / `404` B) |
| **15** | `supplier_advance` | `khataapp.SupplierPayment` (`is_advance=True`) | `supplier__owner=scoped_owner` | `supplier_advances_view`, `suppliers_view` | `_safe_ref` verifies `supplier` & `order` | Denied (`403`) | **VERIFIED** (`200` A / `404` B + APGS deny) |
| **16** | `ledger_account` | `ledger.LedgerAccount` | `owner=scoped_owner` | `reports_view` | History `LedgerEntry` lines filtered strictly by `transaction__owner=scoped_owner` | Denied (`403`) | **VERIFIED** (`200` A / `404` B) |
| **17** | `ledger_transaction` | `ledger.LedgerTransaction` | `owner=scoped_owner` | `reports_view` | Source references recursively checked | Denied (`403`) | **VERIFIED** (`200` A / `404` B + ABAC deny) |
| **18** | `ledger_entry` | `ledger.LedgerEntry` | `transaction__owner=scoped_owner` | `reports_view` | `_safe_ref` verifies `transaction` owner | Denied (`403`) | **VERIFIED** (`200` A / `404` B) |
| **19** | `return_note` | `ledger.ReturnNote` | `owner=scoped_owner` | `billing_view`, `reports_view`, `suppliers_view` | Linked `invoice` owner verified | Own `(owner, invoice__order__party)` (`view_invoices`) | **VERIFIED** (`200` A / `404` B) |
| **20** | `credit_note` | `ledger.ReturnNote` (`note_type='credit'`) | `owner=scoped_owner` | `billing_view`, `reports_view` | Linked `invoice` owner verified | Customer/Own party (`view_invoices`) | **VERIFIED** (`200` A / `404` B) |
| **21** | `debit_note` | `ledger.ReturnNote` (`note_type='debit'`) | `owner=scoped_owner` | `suppliers_view`, `reports_view`, `billing_view` | Linked `invoice` owner verified | Supplier/Own party (`view_invoices`) | Alias verified via `return_note` |
| **22** | `quotation` | `commerce.Quotation` | `Q(party__owner=so) \| Q(created_by_id__in=tenant_u_ids)` | `orders_view`, `crm_view` | `order` & `party` refs verified | Denied (`403`) | **VERIFIED** (`200` A / `404` B) |
| **23** | `supplier_quotation` | `procurement.SupplierQuotation` | `owner=scoped_owner` | `purchase_orders_view` | `supplier` & `rfq` verified `_safe_ref` | Denied (`403`) | **VERIFIED** (`200` A / `404` B) |
| **24** | `rfq` | `procurement.ProcurementRFQ` | `owner=scoped_owner` | `purchase_orders_view` | Scoped directly to `owner=scoped_owner` | Denied (`403`) | **VERIFIED** (`200` A / `404` B) |
| **25** | `approval` | `procurement.ProcurementApproval` | `owner=scoped_owner` | `purchase_orders_view`, `orders_approve` | `order` & `rfq` verified `_safe_ref` | Denied (`403`) | **VERIFIED** (`200` A / `404` B) |
| **26** | `reconciliation` (`three_way_match`) | `procurement.ThreeWayMatch` | `owner=scoped_owner` | `purchase_orders_view`, `reports_view` | `_safe_ref` strips corrupt cross-tenant `po`/`grn`/`invoice`/`supplier` refs | Denied (`403`) | **VERIFIED** (`200` A / `404` B + Corrupt FK test) |
| **27** | `bank_transaction` | `bank_import.BankTransaction` | `account__connection__owner=scoped_owner` | `reports_view`, `billing_view` | Parent connection ownership enforced | Denied (`403`) | **VERIFIED** (`200` A / `404` B) |
| **28** | `business_tenant` | `accounts.User` (root owner) | `entity_id == resolved_owner.id` (for non-superusers) | `dashboard_view` | Never allows querying another business ID | Denied (`403`) | **VERIFIED** (`200` A / `404` B) |

---

## 2. Error-Code Contract Enforced Across Endpoints

| Condition | HTTP Status | JSON Payload Guarantee |
|---|---|---|
| Unauthenticated session (`request.user.is_authenticated == False`) | `401` | Generic `"Authentication required."` (no HTML login redirect or object leak) |
| Forged `entity_type` / invalid `mode` / non-positive or non-numeric `entity_id` | `400` | Generic `"Unsupported record type."` / `"Invalid record identifier."` |
| Missing RBAC/APGS/ABAC or Portal permission, or forbidden Portal entity type | `403` | Generic `"Access denied."` / `"Portal access denied."` |
| Record does not exist, ownerless legacy record (`owner=None`), or belongs to another tenant | `404` | Generic `"Record not found or access denied."` (zero leaked titles/codes) |
| Authorized request (Tenant Owner, granted Sub-User, active `TenantMembership`, Superuser, scoped Portal User) | `200` | Human-readable `display_code` first; `advanced_details` restricted strictly to superuser/staff/explicit admin grant |
