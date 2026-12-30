import os

path = r"C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem\docs\BILLENTRA_COMPLETE_UI_INVENTORY.md"
with open(path, "r", encoding="utf-8") as f:
    text = f.read()

old_snippet = """### Category D: Reports & Accounting
1. **Financial Reports (Routes 7, 8, 44–58):**
   - All 17 report routes render with HTTP 200.
   - Comprehensive dedicated inventory and gap audit cataloged in `docs/BILLENTRA_COMPLETE_REPORTS_INVENTORY.md` (Step 16).
   - Core templates reuse standard `.ds-card`, `.ds-toolbar`, and `.btn-brand` components; module and ERP templates retain legacy wrappers or lack export toolbars.
2. **Enterprise Journal Vouchers (Routes 5, 6):**"""

# Find exact match with tolerance for dash
idx = text.find("### Category D: Reports & Accounting")
end_idx = text.find("### Category E:")
block = text[idx:end_idx]

new_block = """### Category D: Reports & Accounting
1. **Financial Reports (Routes 7, 8, 44–58):**
   - All 17 report routes render with HTTP 200.
   - Comprehensive dedicated inventory and gap audit cataloged in `docs/BILLENTRA_COMPLETE_REPORTS_INVENTORY.md` (Step 16).
   - **Step 17 Core Financial Registers & Cash Books Standardized:**
     - `/reports/transactions/`, `/reports/cash-book/`, `/reports/voucher-report/`, `/reports/day-book/` are now 100% compliant with CRM tokens (`.ds-page`, `.ds-card`, `.ds-toolbar`, `.ds-metric-grid`, `.ds-table-wrap.table-responsive`, `.ds-table`).
     - Enhanced with functional server-side filters (Search, Party, Type, Mode, Dates), verified detail links (`khataapp:party_view`, `khataapp:transaction_view/edit/delete`), and unified exports (Print, Excel with CSV formula injection defense, PDF).
2. **Enterprise Journal Vouchers (Routes 5, 6):**
   - Standardized in Step 10: Renders full double-entry voucher list and form when entitled (`accounting.journal_voucher`), or cleanly aligned upgrade gate when unentitled.

"""

text = text[:idx] + new_block + text[end_idx:]
with open(path, "w", encoding="utf-8") as f:
    f.write(text)
print("Updated Category D in BILLENTRA_COMPLETE_UI_INVENTORY.md!")

