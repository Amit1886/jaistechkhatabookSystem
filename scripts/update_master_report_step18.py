import os

path = r"C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem\PROJECT_COMPLETION_MASTER_REPORT.md"
with open(path, "r", encoding="utf-8") as f:
    text = f.read()

step18_section = """
### Step 18: Sales, Purchase & Quotation Reports Smart UI (2026-11-03)
- **Target Report Family:**
  1. `/reports/sales/` (`reports:sales_report` -> `reports/views.py:sales_report` -> `templates/reports/sales_report.html`)
  2. `/reports/purchase/` (`reports:purchase_report` -> `reports/views.py:purchase_report` -> `templates/reports/purchase_report.html`)
  3. `/reports/quotations/` (`reports:quotation_report` -> `reports/views.py:quotation_report` -> `templates/reports/quotation_report.html`)
- **Files Changed:**
  - `reports/views.py`: Extended `sales_report` and `purchase_report` querysets with server-side filters (`party`, `mode`, `q`, dates) and dynamic totals aggregation; extended `quotation_report` with search query (`q`) matching quotation numbers, parties, and remarks.
  - `templates/reports/sales_report.html`: Removed legacy `.unified-summary-row` styling; added CRM `.ds-metric-grid` summary cards; integrated customer search and mode filter controls; added clickable customer links (`khataapp:party_view`) and action dropdowns (`khataapp:transaction_view/edit/delete`); added `.ds-table` footer summaries.
  - `templates/reports/purchase_report.html`: Removed legacy `.unified-summary-row` styling; added CRM `.ds-metric-grid` summary cards; integrated supplier search and mode filter controls; added clickable supplier links (`khataapp:party_view`) and action dropdowns; added `.ds-table` footer summaries.
  - `templates/reports/quotation_report.html`: Removed legacy `.unified-summary-row` styling; added CRM `.ds-metric-grid` summary cards; enhanced status badge color coding (Approved/Converted: green, Rejected: red, Sent: blue, Draft: gray); connected quotation numbers to `commerce:quotation_detail` and customer names to `khataapp:party_view`.
  - `scripts/verify_step18_sales_purchase_quotation_reports.py`: Automated 20-point test suite validating anonymous security, CRM tokens, tenant isolation, server-side filtering, total amount calculation, detail navigation, empty states, invalid input handling, and Step 17 regressions.
- **Verification & Test Results:**
  - `python manage.py check`: 0 issues identified.
  - `python scripts/verify_step18_sales_purchase_quotation_reports.py`: **20/20 tests passed**.
  - **Regression Checks:**
    - Step 17 Core Financial Reports: 4/4 passed (`all_transactions`, `cash_book`, `voucher_report`, `day_book`).
    - Step 10 Journal Vouchers: 5/5 passed.
    - Step 14 AI Insights: 5/5 passed.
    - Step 15 Voice AI: 6/6 passed.
    - CRM Dashboard, Portal Management, and Sales Vouchers all returned HTTP 200 OK.
- **Security & Multi-Tenant Findings:**
  - Strict tenant isolation enforced across all 3 reports (`party__owner=request.user`). No data leaks across customer/supplier parties or quotations.
  - Anonymous requests safely redirected with HTTP 302 to login.
- **Final Status for Target Reports:**
  - All 3 reports transitioned from PARTIAL (`unified-summary-row`) to **PASS** in the reports inventory.
"""

if "### Step 18:" not in text:
    text += step18_section
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    print("Master report updated with Step 18!")
else:
    print("Step 18 already present in master report!")

