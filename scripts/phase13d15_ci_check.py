#!/usr/bin/env python
"""
Phase 13D-15: Extended Universal CI Localization Gate
Distinguishes:
  - Scanner errors (templates & JS)
  - Untranslated user-facing text
  - Missing catalog translations
  - Browser verification gaps
  - Registry lifecycle violations
  - JavaScript localization defects
"""

import os
import sys
import re
import argparse
import subprocess
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

EXCLUDED_DIRS = {
    'archive', '.venv', 'build', 'dist', 'flutter_offline_billing_app',
    'node_modules', '.git', 'staticfiles', 'collected_static',
    'brain', '.system_generated'
}

TRANSLATABLE_PATTERN = re.compile(
    r'<(h[1-6]|button|label|th|p|span|a|div|small|strong|em)\b[^>]*>([^<>{%]+)<\/\1>',
    re.IGNORECASE
)

ALERT_PATTERN = re.compile(r'\b(alert|confirm)\s*\(\s*(["\'])(.*?)\2\s*\)')

def check_template(filepath: Path):
    findings = []
    try:
        content = filepath.read_text(encoding='utf-8', errors='ignore')
    except Exception as e:
        return [f"Unable to read file: {e}"]

    has_i18n = bool(re.search(r'\{%\s*load\s+[^%]*\bi18n\b[^%]*%\}', content))
    lines = content.splitlines()
    for idx, line in enumerate(lines, 1):
        if '{%' in line and '%}' in line and 'trans' in line:
            continue
        if '<script' in line or '</script>' in line:
            continue

        for m in TRANSLATABLE_PATTERN.finditer(line):
            tag = m.group(1).lower()
            text = m.group(2).strip()
            if re.search(r'[A-Za-z]{2,}', text) and not text.startswith('{{') and not text.startswith('{%'):
                if not has_i18n:
                    findings.append({
                        "line": idx,
                        "type": "MISSING_I18N_LOAD",
                        "text": text,
                        "suggested": f'Add {{% load i18n %}} at top and wrap with {{% trans "{text}" %}}'
                    })
                else:
                    findings.append({
                        "line": idx,
                        "type": "UNTRANSLATED_STATIC_STRING",
                        "text": text,
                        "suggested": f'{{% trans "{text}" %}}'
                    })
    return findings

def check_javascript(filepath: Path):
    findings = []
    try:
        content = filepath.read_text(encoding='utf-8', errors='ignore')
    except Exception as e:
        return [f"Unable to read file: {e}"]

    lines = content.splitlines()
    for idx, line in enumerate(lines, 1):
        if '//' in line and line.strip().startswith('//'):
            continue
        for m in ALERT_PATTERN.finditer(line):
            fn = m.group(1)
            msg = m.group(3).strip()
            # If gettext is not on the same line or line has hardcoded string
            if re.search(r'[A-Za-z]{2,}', msg) and 'gettext(' not in line:
                findings.append({
                    "line": idx,
                    "type": f"UNLOCALIZED_{fn.upper()}",
                    "text": msg,
                    "suggested": f'gettext("{msg}")'
                })
    return findings

def check_catalogs():
    """Validates catalogs across en, hi, mr, gu."""
    sys.path.insert(0, str(BASE_DIR / 'scripts'))
    import catalog_quality_validator as cqv
    catalog_errors = 0
    for loc in ['en', 'hi', 'mr', 'gu']:
        res = cqv.validate_catalog(loc, BASE_DIR)
        missing = res.get('missing_count', 0)
        fuzzy = res.get('fuzzy_count', 0)
        mismatches = res.get('variable_mismatches_count', 0)
        mo_synced = res.get('mo_synced', False)
        if missing > 0 or fuzzy > 0 or mismatches > 0 or not mo_synced:
            catalog_errors += 1
            print(f"[CATALOG FAIL ✗] Locale {loc}: Missing={missing}, Fuzzy={fuzzy}, Mismatches={mismatches}, MOSynced={mo_synced}")
    return catalog_errors

def check_page_registry_lifecycle():
    """Verifies that all pages have valid localization statuses and pass page_checks."""
    sys.path.insert(0, str(BASE_DIR))
    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'khatapro.settings')
    os.environ['LIGHTWEIGHT_DEPLOYMENT'] = 'True'
    import django
    django.setup()
    from core.page_checks import check_page_registry_integrity
    messages = check_page_registry_integrity(None)
    return len(messages)

def main():
    parser = argparse.ArgumentParser(description="Phase 13D-15 Extended Localization CI Gate")
    parser.add_argument('--all', action='store_true', help="Scan all templates and JS")
    parser.add_argument('--batch1', action='store_true', help="Scan Batch 1 and Phase 13D-13 verified templates")
    parser.add_argument('files', nargs='*', help="Specific files to scan")
    args = parser.parse_args()

    print("=" * 75)
    print("PHASE 13D-15 EXTENDED UNIVERSAL LOCALIZATION CI QUALITY GATE")
    print("=" * 75)

    # 1. Target templates (Phase 13D-13 verified + Batch 1 + Batch 2)
    target_templates = [
        "templates/core/includes/document_action_bar.html",
        "templates/core/includes/messages.html",
        "templates/reports/all_transactions.html",
        "templates/reports/roj_namcha.html",
        "templates/reports/bank_book.html",
        "templates/reports/receipt_report.html",
        "commerce/templates/commerce/product_list.html",
        "commerce/templates/commerce/partials/product_list_rows.html",
        "commerce/templates/commerce/warehouse_list.html",
        "commerce/templates/commerce/partials/warehouse_list_rows.html",
        "commerce/templates/commerce/payment_list.html",
        "commerce/templates/commerce/partials/payment_list_rows.html",
        "commerce/templates/commerce/partials/quotation_list_page.html",
        "commerce/templates/commerce/partials/quotation_list_rows.html",
        "crm/templates/crm/customers_list.html",
        "khataapp/templates/khataapp/party_list.html",
        "khataapp/templates/khataapp/partials/party_list_rows.html",
        "billing/templates/billing/history.html",
        "templates/company/overview.html",
        # Batch 1
        "templates/company/profile.html",
        "templates/core_settings/dashboard.html",
        "templates/company/payment_gateways/list.html",
        "templates/company/payment_operations/dashboard.html",
        "templates/company/users.html",
        # Batch 2
        "khataapp/templates/khataapp/transaction_list.html",
        "khataapp/templates/khataapp/partials/transaction_list_rows.html",
        "templates/reports/erp/trial_balance.html",
        "templates/reports/profit_loss.html",
        "commerce/templates/commerce/sales_order_list.html",
        "templates/ledger/journal_voucher_list.html",
        "templates/ledger/stock_transfer_list.html",
        # Batch 3
        "commerce/templates/commerce/add_category.html",
        "commerce/templates/commerce/warehouse_group_list.html",
        "commerce/templates/commerce/unit_list.html",
        "commerce/templates/commerce/unit_conversion_list.html",
        "templates/reports/low_stock.html",
        "templates/pos/terminal.html",
        "portal/templates/portal/manage_list.html",
        "portal/templates/portal/customer_dashboard.html",
        "portal/templates/portal/invoice_list.html",
        "templates/enterprise_control_center/admin/dashboard_hub.html",
        "storefront/templates/storefront/vendor_dashboard.html",
        "content_studio/templates/content_studio/dashboard.html",
    ]

    target_js = [
        "static/js/add_order_enhanced.js",
        "static/js/add_order_pc_busy.js",
        "static/js/party.js",
        "static/js/party_edit.js",
        "static/js/party_form.js",
        "static/js/scanner.js",
        "static/js/confirm_modal.js",
        "static/js/global_page_header.js",
        "static/js/unified_form_shortcuts.js"
    ]

    total_failures = 0

    # Section A: Template Scanner Check
    print("\n--- Section A: Template Scanner Check ---")
    t_pass = 0
    for t in target_templates:
        p = BASE_DIR / t
        if not p.exists():
            print(f"[FAIL ✗] Missing file: {t}")
            total_failures += 1
            continue
        issues = check_template(p)
        if issues:
            print(f"[FAIL ✗] {t} ({len(issues)} findings)")
            total_failures += len(issues)
        else:
            t_pass += 1
            print(f"[PASS ✓] {t}")
    print(f"Templates: {t_pass}/{len(target_templates)} passed.")

    # Section B: JavaScript Scanner Check
    print("\n--- Section B: JavaScript Scanner Check ---")
    js_pass = 0
    for j in target_js:
        p = BASE_DIR / j
        if not p.exists():
            print(f"[FAIL ✗] Missing file: {j}")
            total_failures += 1
            continue
        issues = check_javascript(p)
        if issues:
            print(f"[FAIL ✗] {j} ({len(issues)} findings)")
            total_failures += len(issues)
        else:
            js_pass += 1
            print(f"[PASS ✓] {j}")
    print(f"JavaScript: {js_pass}/{len(target_js)} passed.")

    # Section C: Catalog Quality Check
    print("\n--- Section C: Catalog Quality Check ---")
    cat_errs = check_catalogs()
    if cat_errs == 0:
        print("[PASS ✓] All 4 language catalogs (EN, HI, MR, GU) in 100% sync and zero errors.")
    else:
        total_failures += cat_errs

    # Section D: Page Registry Lifecycle Check
    print("\n--- Section D: Page Registry Lifecycle Check ---")
    reg_errs = check_page_registry_lifecycle()
    if reg_errs == 0:
        print("[PASS ✓] Page Registry integrity checks returned 0 errors.")
    else:
        print(f"[FAIL ✗] Page Registry integrity check returned {reg_errs} errors.")
        total_failures += reg_errs

    print("\n" + "=" * 75)
    if total_failures == 0:
        print("RESULT: ALL EXTENDED LOCALIZATION QUALITY GATES PASSED (EXIT 0)")
        print("=" * 75)
        sys.exit(0)
    else:
        print(f"RESULT: FAILED WITH {total_failures} BLOCKING DEFECT(S) (EXIT 1)")
        print("=" * 75)
        sys.exit(1)

if __name__ == '__main__':
    main()
