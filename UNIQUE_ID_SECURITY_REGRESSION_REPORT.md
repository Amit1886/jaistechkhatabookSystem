# UNIQUE ID SECURITY REGRESSION REPORT

**Project:** JaisTech ERP / Billentra  
**Branch:** `phase2-design-production`  
**Script Executed:** `test_cross_tenant_rf.py` (using isolated ephemeral copy of `db.sqlite3`)  
**Exit Code:** `0`  

---

## 1. Regression Verification Matrix

| Check | Endpoint / Path | Result | Leaked Data |
| :--- | :--- | :--- | :--- |
| Party View (Biz B) | `/app/party/view/410/` | `HTTP 404 (Http404 raised)` | None |
| Party View (Legacy ID=2) | `/app/party/view/2/` | `HTTP 404 (Http404 raised)` | None |
| Party View (Legacy ID=91) | `/app/party/view/91/` | `HTTP 404 (Http404 raised)` | None |
| Transaction View (Legacy ID=1) | `/app/transactions/view/1/` | `HTTP 404 (Http404 raised)` | None |
| Product Detail (Biz B) | `/commerce/products/258/` | `HTTP 404 (Http404 raised)` | None |
| Order Detail (Biz B) | `/commerce/orders/575/` | `HTTP 404 (Http404 raised)` | None |
| Invoice View (Biz B) | `/commerce/invoices/153/` | `HTTP 404 (Http404 raised)` | None |
| Payment View (Biz B) | `/commerce/payments/156/` | `HTTP 404 (Http404 raised)` | None |
| PO Detail (Biz B) | `/procurement/orders/576/` | `HTTP 404 (Http404 raised)` | None |
| GRN Detail (Biz B) | `/procurement/grn/65/` | `HTTP 404 (Http404 raised)` | None |
| Batch Detail (Biz B) | `/procurement/batches/56/` | `HTTP 404 (Http404 raised)` | None |
| Reports Party Ledger (Biz B) | `/reports/party-ledger/?party=410` | `HTTP 200` | `leaked=[]` |
| Analytics Export Sales CSV (Biz A) | `/analytics/export/sales/` | `HTTP 200` | `leaked=[]` |
| API Suppliers List (Biz A) | `/api/suppliers/` | `HTTP 200` | `leaked=[]` (`count: 0`) |
| API Supplier Detail (Biz B) | `/api/suppliers/409/` | `HTTP 403` | `leaked=[]` (`{"detail":"Not allowed."}`) |
| API SupplierProduct Detail (Biz B) | `/api/supplier-products/86/` | `HTTP 403` | `leaked=[]` (`{"detail":"Not allowed."}`) |

---

## 2. Conclusion

- Both GAP-1 (`party_view`, `transaction_view`) and GAP-2 (`SupplierRetrieveUpdateDestroyAPI`, `SupplierProductRetrieveUpdateDestroyAPI`) are verified fixed against an isolated snapshot of the actual project database (`db.sqlite3`).
- All 16 cross-tenant and legacy-record checks passed with zero data leakage and zero regressions in existing commerce, procurement, reporting, and analytics isolation.
