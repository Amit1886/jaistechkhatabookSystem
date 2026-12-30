import os

path = r"C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem\docs\BILLENTRA_COMPLETE_UI_INVENTORY.md"
with open(path, "r", encoding="utf-8") as f:
    text = f.read()

idx = text.find("### Category D: Reports & Accounting")
end_idx = text.find("2. **Enterprise Journal Vouchers (Routes 5, 6):**")
block = text[idx:end_idx]

new_block = """### Category D: Reports & Accounting
1. **Financial Reports (Routes 7, 8, 44–58):**
   - All 17 report routes render with HTTP 200.
   - Comprehensive dedicated inventory and gap audit cataloged in `docs/BILLENTRA_COMPLETE_REPORTS_INVENTORY.md` (Step 16).
   - **Step 17 Core Financial Registers & Cash Books Standardized:**
     - `/reports/transactions/`, `/reports/cash-book/`, `/reports/voucher-report/`, `/reports/day-book/` are 100% compliant with CRM tokens (`.ds-page`, `.ds-card`, `.ds-toolbar`, `.ds-metric-grid`, `.ds-table-wrap.table-responsive`, `.ds-table`), functional filters, and verified detail links.
   - **Step 18 Sales, Purchase & Quotation Reports Standardized:**
     - `/reports/sales/`, `/reports/purchase/`, `/reports/quotations/` standardized to CRM tokens with `.unified-summary-row` legacy classes completely purged.
     - Backend server-side search, party/customer/supplier dropdowns, payment mode, quotation status, and date filters now fully active.
     - Clickable party links (`khataapp:party_view`), transaction action dropdowns (`khataapp:transaction_view/edit/delete`), and quotation detail links (`commerce:quotation_detail`) fully verified with multi-tenant isolation.
"""

text = text[:idx] + new_block + text[end_idx:]
with open(path, "w", encoding="utf-8") as f:
    f.write(text)
print("Updated Category D in BILLENTRA_COMPLETE_UI_INVENTORY.md with Step 18!")

