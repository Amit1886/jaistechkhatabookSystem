import os

path = r"C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem\docs\BILLENTRA_COMPLETE_UI_INVENTORY.md"
with open(path, "r", encoding="utf-8") as f:
    text = f.read()

target = """   - **Step 20 Party Ledger & Outstanding Reports Standardized:**
     - `/reports/party-ledger/` and `/reports/outstanding/` standardized to CRM tokens with unified export toolbars (Print, Excel, PDF), responsive table wrappers, and KPI metric cards.
     - Party Ledger equipped with authoritative opening balance calculation prior to `date_from`, period debit/credit totals, running balance calculation, transaction type/voucher type/search filtering, and clickable transaction view links (`khataapp:transaction_view`).
     - Outstanding Report equipped with customer/supplier party-type filtering, balance status filtering (Receivable > 0, Payable < 0, Cleared = 0), party search, total receivable/payable/net exposure summary metrics, clickable party 360 links (`khataapp:party_view`), and direct ledger drill-down links."""

replacement = """   - **Step 20 Party Ledger & Outstanding Reports Standardized:**
     - `/reports/party-ledger/` and `/reports/outstanding/` standardized to CRM tokens with unified export toolbars (Print, Excel, PDF), responsive table wrappers, and KPI metric cards.
     - Party Ledger equipped with authoritative opening balance calculation prior to `date_from`, period debit/credit totals, running balance calculation, transaction type/voucher type/search filtering, and clickable transaction view links (`khataapp:transaction_view`).
     - Outstanding Report equipped with customer/supplier party-type filtering, balance status filtering (Receivable > 0, Payable < 0, Cleared = 0), party search, total receivable/payable/net exposure summary metrics, clickable party 360 links (`khataapp:party_view`), and direct ledger drill-down links.
   - **Step 21 Global Reports KPI Cards Horizontal Standardization:**
     - Centrally standardized `.ds-metric-grid` and `.ds-metric-card` in `static/css/ds_system.css` using modern CSS Grid with fluid responsive breakpoints: desktop (4 to 5 auto-fit columns), tablet (2 columns), and mobile (compact 2-column or 1-column).
     - Upgraded 18 active report templates across `reports/` and `accounts/` to pure `.ds-metric-grid`, removing conflicting Bootstrap `row g-3` / `col-md-*` wrappers that previously forced vertical card stacking on narrow screens.
     - Standardized KPI cards in `/reports/profit-loss/`, `/accounts/party/<id>/ledger/`, and `/accounts/ledger/` into canonical `.ds-metric-grid` cards."""

assert target in text, "target block not found in BILLENTRA_COMPLETE_UI_INVENTORY.md"
text = text.replace(target, replacement)

with open(path, "w", encoding="utf-8") as f:
    f.write(text)
print("Updated BILLENTRA_COMPLETE_UI_INVENTORY.md for Step 21 successfully!")

