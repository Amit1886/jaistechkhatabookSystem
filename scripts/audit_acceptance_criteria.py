import os
import sys
import pathlib
import re

root_dir = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(root_dir))

if os.name == "nt":
    os.environ.setdefault("DESKTOP_MODE", "1")
    os.environ.setdefault("LIGHTWEIGHT_DEPLOYMENT", "1")

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'khatapro.settings')

import django
django.setup()

from django.urls import reverse, resolve

key_list_templates = [
    # CRM
    ("CRM Customers", "crm/templates/crm/customers_list.html", "crm/templates/crm/partials/customer_list_rows.html"),
    ("CRM Deals", "crm/templates/crm/deals_list.html", ""),
    ("CRM Pipelines", "crm/templates/crm/pipeline_list.html", ""),
    ("CRM Followups", "crm/templates/crm/followups_list.html", ""),
    ("CRM Calls", "crm/templates/crm/calls_list.html", ""),
    ("CRM Notes", "crm/templates/crm/notes_list.html", ""),
    ("CRM Leads", "crm/templates/crm/leads_unified.html", ""),
    # Commerce
    ("Commerce Invoices", "commerce/templates/commerce/invoice_list.html", "commerce/templates/commerce/partials/invoice_list_rows.html"),
    ("Commerce Orders", "commerce/templates/commerce/sales_order_list.html", "commerce/templates/commerce/partials/order_list_rows.html"),
    ("Commerce Payments", "commerce/templates/commerce/payment_list.html", "commerce/templates/commerce/partials/payment_list_rows.html"),
    ("Commerce Quotations", "commerce/templates/commerce/quotation_list.html", "commerce/templates/commerce/partials/quotation_list_rows.html"),
    ("Commerce Products", "commerce/templates/commerce/product_list.html", "commerce/templates/commerce/partials/product_list_rows.html"),
    ("Commerce Warehouses", "commerce/templates/commerce/warehouse_list.html", "commerce/templates/commerce/partials/warehouse_list_rows.html"),
    # Khataapp
    ("Parties", "khataapp/templates/khataapp/party_list.html", "khataapp/templates/khataapp/partials/party_list_rows.html"),
    ("Transactions", "khataapp/templates/khataapp/transaction_list.html", "khataapp/templates/khataapp/partials/transaction_list_rows.html"),
    # Ledger
    ("Journal Vouchers", "templates/ledger/journal_voucher_list.html", ""),
    ("Stock Transfers", "templates/ledger/stock_transfer_list.html", ""),
    ("Return Notes", "templates/ledger/return_note_list.html", ""),
]

findings = []

for name, main_tpl, part_tpl in key_list_templates:
    main_path = root_dir / main_tpl
    part_path = root_dir / part_tpl if part_tpl else None
    
    content = ""
    if main_path.exists():
        content += main_path.read_text(encoding="utf-8", errors="replace")
    else:
        findings.append(f"MISSING FILE: {main_tpl}")
        continue
        
    if part_path and part_path.exists():
        content += "\n" + part_path.read_text(encoding="utf-8", errors="replace")

    # Check 1: Clickable detail link
    has_detail = any(x in content for x in ["_detail", "detail_url", "_360", "view_url", "edit_url", "/detail/"])
    # Check 2: Search input
    has_search = any(x in content for x in ['name="search"', 'name="q"', 'placeholder="Search', 'type="search"'])
    # Check 3: Filters
    has_filter = any(x in content for x in ['<select', 'name="status"', 'name="filter', 'filter-bar', 'ds-filter-bar'])
    # Check 4: Pagination
    has_pagination = any(x in content for x in ['page_obj', 'pagination', 'ajax-pagination', 'has_next', 'has_previous'])
    # Check 5: Export (CSV / Excel / PDF)
    has_export = any(x in content for x in ['export', 'csv', 'excel', 'xlsx', 'Export'])
    # Check 6: Import
    has_import = any(x in content for x in ['import', 'upload', 'bulk_upload', 'Import'])
    # Check 7: Bulk actions
    has_bulk = any(x in content for x in ['bulk', 'checkbox', 'select_all', 'batch'])
    # Check 8: Print
    has_print = any(x in content for x in ['print', 'window.print'])

    findings.append({
        "name": name,
        "detail_link": has_detail,
        "search": has_search,
        "filter": has_filter,
        "pagination": has_pagination,
        "export": has_export,
        "import": has_import,
        "bulk": has_bulk,
        "print": has_print,
    })

print(f"{'Module / List':<22} | {'Detail':<6} | {'Search':<6} | {'Filter':<6} | {'Page':<6} | {'Export':<6} | {'Import':<6} | {'Bulk':<6} | {'Print':<6}")
print("-" * 85)
for f in findings:
    if isinstance(f, dict):
        print(f"{f['name']:<22} | {str(f['detail_link']):<6} | {str(f['search']):<6} | {str(f['filter']):<6} | {str(f['pagination']):<6} | {str(f['export']):<6} | {str(f['import']):<6} | {str(f['bulk']):<6} | {str(f['print']):<6}")
    else:
        print(f)

