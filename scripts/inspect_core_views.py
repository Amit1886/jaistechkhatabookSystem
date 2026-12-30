import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "khatapro.settings")
os.environ.setdefault("LIGHTWEIGHT_DEPLOYMENT", "1")

import django
django.setup()

from django.urls import resolve

routes_to_inspect = [
    # Commerce
    ("/commerce/orders/", "commerce:order_list"),
    ("/commerce/orders/sales/", "commerce:sales_order_list"),
    ("/commerce/orders/purchase/", "commerce:purchase_order_list"),
    ("/commerce/invoices/", "commerce:invoice_list"),
    ("/commerce/payments/", "commerce:payment_list"),
    ("/commerce/quotations/", "commerce:quotation_list"),
    ("/commerce/sales/voucher/list/", "commerce:voucher_list"),
    ("/commerce/products/", "commerce:product_list"),
    ("/commerce/warehouses/", "commerce:warehouse_list"),
    ("/commerce/warehouses/groups/", "commerce:warehouse_group_list"),
    ("/commerce/inventory/units/", "commerce:unit_list"),
    ("/commerce/inventory/unit-conversions/", "commerce:unit_conversion_list"),
    # Ledger & Close
    ("/ledger/credit-notes/", "ledger:credit_note_list"),
    ("/ledger/debit-notes/", "ledger:debit_note_list"),
    ("/ledger/journal-vouchers/", "ledger:journal_voucher_list"),
    ("/ledger/stock-transfers/", "ledger:stock_transfer_list"),
    ("/ledger/financial-close/", "ledger:financial_close_dashboard"),
    # Reports
    ("/reports/day-book/", "reports:day_book"),
    ("/reports/cash-book/", "reports:cash_book"),
    ("/reports/bank-book/", "reports:bank_book"),
    ("/reports/erp/trial-balance/", "reports:erp_trial_balance"),
    ("/reports/erp/profit-loss/", "reports:erp_profit_loss"),
    ("/reports/erp/balance-sheet/", "reports:erp_balance_sheet"),
    ("/reports/roj-namcha/", "reports:roj_namcha"),
    # CRM & Parties
    ("/crm/customers/", "crm:customers_list"),
    ("/crm/leads/", "crm:leads_unified"),
    ("/crm/deals/", "crm:deals_list"),
    ("/crm/calls/", "crm:calls_list"),
    ("/crm/followups/", "crm:followups_list"),
    # Accounts / Expenses
    ("/accounts/expenses/", "accounts:expense_list"),
    # Bank Import & Automation
    ("/automation/bank-import/", "bank_import:connected_dashboard"),
    ("/automation/bank-import/sync-history/", "bank_import:bank_sync_history"),
    ("/automation/bank-import/transactions/", "bank_import:consolidated_transactions"),
    ("/automation/bank-import/accounts/", "bank_import:bank_accounts_list"),
    ("/automation/bank-import/brs/", "bank_import:bank_reconciliation_statement"),
    ("/automation/bank-import/gateway-reconciliation/", "bank_import:gateway_reconciliation"),
    # POS
    ("/pos/dashboard/", "pos:dashboard"),
    ("/pos/shifts/", "pos:shifts_list"),
    ("/pos/counters/", "pos:counter_list"),
    # Billing
    ("/billing/dashboard/", "billing:dashboard"),
    ("/billing/users/", "billing:users_manage"),
]

for url, name in routes_to_inspect:
    try:
        match = resolve(url)
        print(f"URL: {url} | Match: {match.view_name} | Func: {match.func.__name__}")
    except Exception as e:
        print(f"URL: {url} -> ERROR: {e}")
