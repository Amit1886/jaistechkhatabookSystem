import os

report_templates = [
    "templates/reports/all_transactions.html",
    "templates/reports/cash_book.html",
    "templates/reports/voucher_report.html",
    "templates/reports/day_book.html",
    "templates/reports/sales_report.html",
    "templates/reports/purchase_report.html",
    "templates/reports/quotation_report.html",
    "templates/reports/stock_summary.html",
    "templates/reports/low_stock.html",
    "templates/reports/modules/inventory_summary.html",
    "templates/reports/modules/inventory_books.html",
    "templates/reports/party_ledger.html",
    "templates/reports/outstanding.html",
    "templates/reports/profit_loss.html",
    "templates/reports/audit_trail.html",
    "templates/reports/modules/mis_report.html",
    "accounts/templates/accounts/party_ledger.html",
    "accounts/templates/accounts/ledger_list.html",
]

for p in report_templates:
    if os.path.exists(p):
        with open(p, "r", encoding="utf-8") as f:
            content = f.read()
        old_pattern = 'class="ds-metric-grid row g-3"'
        if old_pattern in content:
            content = content.replace(old_pattern, 'class="ds-metric-grid"')
            with open(p, "w", encoding="utf-8") as f:
                f.write(content)
            print(f"Cleaned bootstrap row g-3 from: {p}")
        else:
            print(f"Already pure ds-metric-grid: {p}")

