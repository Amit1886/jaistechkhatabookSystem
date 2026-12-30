import os

path = r"C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem\PROJECT_COMPLETION_MASTER_REPORT.md"
with open(path, "r", encoding="utf-8") as f:
    text = f.read()

step17_section = """
### Step 17: Core Financial Registers & Cash Books Smart UI (2026-11-03)
- **Target Report Family:**
  1. `/reports/transactions/` (`reports:all_transactions` -> `reports/views.py:all_transactions` -> `templates/reports/all_transactions.html`)
  2. `/reports/cash-book/` (`reports:cash_book` -> `reports/views.py:cash_book` -> `templates/reports/cash_book.html`)
  3. `/reports/voucher-report/` (`reports:voucher_report` -> `reports/views.py:voucher_report` -> `templates/reports/voucher_report.html`)
  4. `/reports/day-book/` (`reports:day_book` -> `reports/views.py:day_book` -> `templates/reports/day_book.html`)
- **Files Changed:**
  - `reports/views.py`: Enhanced querysets with server-side filters (`party`, `type`, `mode`, `q`, dates) while preserving original accounting formulas and aggregations (`credit_total`, `debit_total`, `total_in`, `total_out`, `balance`).
  - `templates/reports/all_transactions.html`: Upgraded with unified export toolbar (`data-export="print|excel|pdf"`), KPI metrics grid, server-side filter bar, verified party links (`khataapp:party_view`), and transaction action dropdowns (`khataapp:transaction_view/edit/delete`).
  - `templates/reports/cash_book.html`: Upgraded with unified export toolbar, cash flow summary cards, party dropdown filter, flow badges, verified party links, and transaction action dropdowns.
  - `templates/reports/voucher_report.html`: Upgraded with export toolbar, voucher volume KPI metrics, search and mode filters, clickable voucher # (`khataapp:transaction_view`), and party links.
  - `templates/reports/day_book.html`: Upgraded with date selection, day KPI metrics, search, party, and mode filters, verified party links, and transaction action dropdowns.
  - `static/js/unified_export.js`: Hardened `csvEscape` function against spreadsheet formula injection (`=`, `+`, `-`, `@`).
  - `scripts/verify_step17_core_financial_reports.py`: Comprehensive 20-point automated test suite covering anonymous security, CRM token compliance, tenant isolation, server-side filtering, aggregation totals, detail navigation, print/export triggers, empty states, and invalid input robustness.
- **Verification & Test Results:**
  - `python manage.py check`: 0 issues identified.
  - `python scripts/verify_step17_core_financial_reports.py`: **20/20 tests passed**.
  - **Regression Checks:**
    - Step 10 Journal Vouchers: 5/5 passed.
    - Step 14 AI Insights: 5/5 passed.
    - Step 15 Voice AI: 6/6 passed.
    - CRM Dashboard, Portal Management, and Sales Vouchers all returned HTTP 200 OK.
- **Security & Multi-Tenant Findings:**
  - Multi-tenant isolation is strictly enforced across all 4 reports (`party__owner=request.user`). Zero data leakage between tenants verified in test assertions.
  - Anonymous requests strictly redirected with HTTP 302 to login.
- **Final Status for Target Reports:**
  - All 4 reports transitioned from PARTIAL (gaps) to **PASS** in the reports inventory.
"""

if "### Step 17:" not in text:
    text += step17_section
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    print("Master report updated with Step 17!")
else:
    print("Step 17 already present in master report!")

