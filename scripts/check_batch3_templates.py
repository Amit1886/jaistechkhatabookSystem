import os
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))
from scripts.universal_template_scanner import scan_template_file

targets = [
    'commerce/templates/commerce/add_category.html',
    'commerce/templates/commerce/warehouse_group_list.html',
    'commerce/templates/commerce/unit_list.html',
    'commerce/templates/commerce/unit_conversion_list.html',
    'templates/reports/low_stock.html',
    'pos/templates/pos/terminal.html',
    'selfcheckout/templates/selfcheckout/kiosk.html',
    'portal/templates/portal/manage_list.html',
    'portal/templates/portal/customer_dashboard.html',
    'portal/templates/portal/invoice_list.html',
    'templates/enterprise_control_center/admin/dashboard_hub.html',
    'storefront/templates/storefront/vendor_dashboard.html',
    'content_studio/templates/content_studio/dashboard.html',
]

print("=== TEMPLATE AUDIT FOR BATCH 3 ===")
for t in targets:
    p = BASE_DIR / t
    if p.exists():
        res = scan_template_file(p, t)
        print(f"{t:55} | i18n: {str(res['has_i18n']):5} | trans: {res['trans_tags_count']:3} | findings: {res['findings_count']:3} | compliant: {res['is_compliant']}")
    else:
        print(f"{t:55} | NOT FOUND")
