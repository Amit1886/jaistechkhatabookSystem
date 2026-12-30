import os

path = r"C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem\docs\BILLENTRA_COMPLETE_UI_INVENTORY.md"
with open(path, "r", encoding="utf-8") as f:
    text = f.read()

target = """   - **Step 18 Sales, Purchase & Quotation Reports Standardized:**
     - `/reports/sales/`, `/reports/purchase/`, `/reports/quotations/` standardized to CRM tokens with `.unified-summary-row` legacy classes completely purged.
     - Backend server-side search, party/customer/supplier dropdowns, payment mode, quotation status, and date filters now fully active.
     - Clickable party links (`khataapp:party_view`), transaction action dropdowns (`khataapp:transaction_view/edit/delete`), and quotation detail links (`commerce:quotation_detail`) fully verified with multi-tenant isolation."""

replacement = """   - **Step 18 Sales, Purchase & Quotation Reports Standardized:**
     - `/reports/sales/`, `/reports/purchase/`, `/reports/quotations/` standardized to CRM tokens with `.unified-summary-row` legacy classes completely purged.
     - Backend server-side search, party/customer/supplier dropdowns, payment mode, quotation status, and date filters now fully active.
     - Clickable party links (`khataapp:party_view`), transaction action dropdowns (`khataapp:transaction_view/edit/delete`), and quotation detail links (`commerce:quotation_detail`) fully verified with multi-tenant isolation.
   - **Step 19 Stock & Inventory Reports Standardized:**
     - `/reports/stock-summary/`, `/reports/low-stock/`, `/reports/inventory-summary/`, `/reports/inventory-books/` standardized to CRM tokens (`.ds-page`, `.ds-card`, `.ds-toolbar`, `.ds-metric-grid`, `.ds-table-wrap.table-responsive`, `.ds-table`).
     - Migrated `inventory-summary` and `inventory-books` from legacy `core/pc_universal.html` and `.unified-*` classes to canonical `base.html`.
     - Added server-side category/warehouse filtering, product links (`commerce:product_detail`), warehouse links (`commerce:warehouse_view`), and itemized ledger drill-downs (`reports:inventory_books`).
   - **Step 20 Party Ledger & Outstanding Reports Standardized:**
     - `/reports/party-ledger/` and `/reports/outstanding/` standardized to CRM tokens with unified export toolbars (Print, Excel, PDF), responsive table wrappers, and KPI metric cards.
     - Party Ledger equipped with authoritative opening balance calculation prior to `date_from`, period debit/credit totals, running balance calculation, transaction type/voucher type/search filtering, and clickable transaction view links (`khataapp:transaction_view`).
     - Outstanding Report equipped with customer/supplier party-type filtering, balance status filtering (Receivable > 0, Payable < 0, Cleared = 0), party search, total receivable/payable/net exposure summary metrics, clickable party 360 links (`khataapp:party_view`), and direct ledger drill-down links."""

assert target in text, "target block not found in BILLENTRA_COMPLETE_UI_INVENTORY.md"
text = text.replace(target, replacement)

with open(path, "w", encoding="utf-8") as f:
    f.write(text)
print("Updated BILLENTRA_COMPLETE_UI_INVENTORY.md for Steps 19 & 20 successfully!")

