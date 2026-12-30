import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "khatapro.settings")
os.environ.setdefault("LIGHTWEIGHT_DEPLOYMENT", "1")

import django
django.setup()

from django.test import RequestFactory
from django.contrib.auth import get_user_model
from django.urls import reverse
from decimal import Decimal

User = get_user_model()
rf = RequestFactory()
user = User.objects.filter(username="Shadab").first() or User.objects.filter(is_superuser=True).first()
assert user is not None, "Primary user must exist"

def test_page(url_name, view_func, expected_strings=[], kwargs={}):
    url = reverse(url_name, kwargs=kwargs) if kwargs else reverse(url_name)
    req = rf.get(url)
    req.user = user
    resp = view_func(req, **kwargs)
    assert resp.status_code == 200, f"Expected 200 on {url}, got {resp.status_code}"
    content = resp.content.decode("utf-8")
    assert "ds-kpi-grid" in content, f"Expected 'ds-kpi-grid' in {url}"
    assert "ds-kpi-card" in content, f"Expected 'ds-kpi-card' in {url}"
    for s in expected_strings:
        assert s in content, f"Expected string '{s}' in {url}"
    print(f"[PASS] {url_name} ({url}) rendered with ds-kpi-grid & real metrics -> 200 OK")

print("================================================================================")
print("BILLENTRA STEP 73.14: AUTOMATED ERP KPI STANDARDIZATION ACCEPTANCE TEST SUITE")
print("================================================================================")

# 1. Bank Accounts List
from bank_import.views import bank_accounts_list_view
test_page("bank_import:bank_accounts_list", bank_accounts_list_view, ["Total Accounts", "Active Accounts", "Institutions"])

# 2. Bank Sync History
from bank_import.views import bank_sync_history_view
test_page("bank_import:bank_sync_history", bank_sync_history_view, ["Active Accounts", "Supported Banks"])

# 3. Connected Banking Hub
from bank_import.views import connected_finance_dashboard_view
test_page("bank_import:connected_dashboard", connected_finance_dashboard_view, ["Connected Bank Liquidity", "Production Institutions"])

# 4. Bank Consolidated Transactions
from bank_import.views import consolidated_transactions_view
test_page("bank_import:consolidated_transactions", consolidated_transactions_view, ["Total Transactions", "Reconciliation Posture"])

# 5. Financial Close Dashboard
from ledger.views import financial_close_dashboard_view
test_page("ledger:financial_close_dashboard", financial_close_dashboard_view, ["Trial Balance Status", "Pending Gateway Settlements"])

# 6. Trial Balance Report
from reports.erp_views import trial_balance as erp_trial_balance
test_page("reports:erp_trial_balance", erp_trial_balance, ["Opening Balance", "Period Debits", "Period Credits"])

# 7. Day Book
from reports.views import day_book
test_page("reports:day_book", day_book, ["Total Transactions", "Day Credit", "Day Debit"])

# 8. Cash Book
from reports.views import cash_book
test_page("reports:cash_book", cash_book, ["Total Inflow", "Total Outflow", "Net Cash Balance"])

# 9. Bank Book
from reports.views import bank_book_view
test_page("reports:bank_book", bank_book_view, ["Opening Balance", "Total Deposits", "Total Withdrawals", "Closing Bank Balance"])

# 10. Profit & Loss
from reports.views import profit_loss
test_page("reports:profit_loss", profit_loss, ["Total Revenue", "Operating Expense", "Net Calculated Profit"])

# 11. Roj Namcha
from reports.views import roj_namcha
test_page("reports:roj_namcha", roj_namcha, ["Total Received Today", "Cash Received Today", "Net Movement"])

# 12. Commerce Invoices
from commerce.views import invoice_list
test_page("commerce:invoice_list", invoice_list, ["Total Invoices", "Total Billed", "Collected Amount", "Outstanding Balance"])

# 13. Commerce Orders (All)
from commerce.views import order_list
test_page("commerce:order_list", order_list, ["Total Orders", "Confirmed Orders", "Pending Orders", "Cancelled"])

# 14. Commerce Sales Orders
from commerce.views import sales_order_list
test_page("commerce:sales_order_list", sales_order_list, ["Total Orders", "Confirmed Orders"])

# 15. Commerce Purchase Orders
from commerce.views import purchase_order_list
test_page("commerce:purchase_order_list", purchase_order_list, ["Total Orders", "Confirmed Orders"])

# 16. Commerce Payments
from commerce.views import payment_list
test_page("commerce:payment_list", payment_list, ["Total Payments", "Total Received", "Online / Digital", "Cash Received"])

# 17. Commerce Products
from commerce.views import product_list
test_page("commerce:product_list", product_list, ["Total Items", "Total Units in Stock", "Low Stock Items", "Out of Stock"])

# 18. Commerce Warehouses
from commerce.views import warehouse_list
test_page("commerce:warehouse_list", warehouse_list, ["Total Facilities", "Active Depots", "Locations"])

# 19. Commerce Vouchers
from commerce.views import voucher_list
test_page("commerce:voucher_list", voucher_list, ["Total Vouchers", "Voucher Value", "Settled Vouchers", "Pending Vouchers"])

# 20. Commerce Quotations
from commerce.views import QuotationListView
test_page("commerce:quotation_list", QuotationListView.as_view(), ["Total Quotations", "Accepted / Converted", "Pending Proposals"])

# 21. CRM Customers
from crm.views import CustomersListView
test_page("crm:customers_list", CustomersListView.as_view(), ["Total Parties", "Active Customers", "Leads & Prospects"])

# 22. Accounts Expenses
from accounts.views import expense_list
test_page("accounts:expense_list", expense_list, ["Total Expenditure", "Approved Expenses", "Pending Approval"])

# 23. Ledger Journal Vouchers
from ledger.views import journal_voucher_list
test_page("ledger:journal_voucher_list", journal_voucher_list, ["Total Journal Vouchers", "Posted Vouchers", "Draft Vouchers"])

# 24. Ledger Stock Transfers
from ledger.views import stock_transfer_list
test_page("ledger:stock_transfer_list", stock_transfer_list, ["Total Transfers", "Completed Transfers", "Draft / In-Transit"])

# 25. Ledger Credit Notes
from ledger.views import credit_note_list
test_page("ledger:credit_note_list", credit_note_list, ["Total Credit Notes", "Adjustment Value"])

# 26. Ledger Debit Notes
from ledger.views import debit_note_list
test_page("ledger:debit_note_list", debit_note_list, ["Total Debit Notes", "Adjustment Value"])

print("\n>>> ALL 26 CORE ERP MODULE PAGES VERIFIED WITH ZERO ERRORS & FULL KPI PARITY! <<<")
