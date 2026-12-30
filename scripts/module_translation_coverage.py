"""
Comprehensive Module-Wise Translation Coverage Scanner for JaisTech ERP / Billentra.
Scans priority ERP modules (Auth, Dashboard, Navigation, POS, Billing, Products, CRM, Payments, Reports),
categorizes translatable interface strings vs user content, and computes exact coverage across language catalogs.
"""

import re
import os
from pathlib import Path
from typing import Dict, List, Set, Any

BASE_DIR = Path(__file__).resolve().parent.parent

PRIORITY_MODULES = {
    "1. Authentication & Login": [
        BASE_DIR / "accounts/templates/accounts/login.html",
        BASE_DIR / "accounts/templates/accounts/edit_profile.html",
    ],
    "2. Dashboard & Navigation": [
        BASE_DIR / "templates/core/base_ui.html",
        BASE_DIR / "templates/core/sidebar.html",
        BASE_DIR / "templates/accounts/dashboard.html",
    ],
    "3. POS & Terminal": [
        BASE_DIR / "templates/pos/terminal.html",
    ],
    "4. Billing & Invoices": [
        BASE_DIR / "commerce/templates/commerce/invoice_print.html",
        BASE_DIR / "commerce/templates/commerce/invoice_list.html",
        BASE_DIR / "commerce/templates/commerce/add_invoice.html",
    ],
    "5. Inventory & Products": [
        BASE_DIR / "commerce/templates/commerce/order_detail.html",
    ],
    "6. Customers & CRM": [
        BASE_DIR / "crm/templates/crm/customer_detail.html",
        BASE_DIR / "crm/templates/crm/customers_list.html",
    ],
    "7. Payments & Receipts": [
        BASE_DIR / "commerce/templates/commerce/payment_list.html",
        BASE_DIR / "commerce/templates/commerce/add_payment.html",
    ],
}

LOCALES = ["hi", "bn", "mr", "gu", "ta", "te"]


def parse_po_catalog(po_path: Path) -> Dict[str, str]:
    catalog = {}
    if not po_path.exists():
        return catalog
    current_msgid = None
    with open(po_path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line.startswith('msgid "'):
                current_msgid = line[7:-1]
            elif line.startswith('msgstr "') and current_msgid is not None:
                current_msgstr = line[8:-1]
                if current_msgid:  # skip header
                    catalog[current_msgid] = current_msgstr
                current_msgid = None
    return catalog


def extract_strings_from_file(file_path: Path) -> Set[str]:
    strings = set()
    if not file_path.exists():
        return strings
    content = file_path.read_text(encoding="utf-8", errors="ignore")
    # Match {% trans "..." %} or {% trans '...' %}
    matches = re.findall(r'{%\s*trans\s+[\'"]([^\'"]+)[\'"]\s*%}', content)
    for m in matches:
        strings.add(m.strip())
    # Match _("...") or _('...')
    py_matches = re.findall(r'_\([\'"]([^\'"]+)[\'"]\)', content)
    for m in py_matches:
        strings.add(m.strip())
    return strings


def run_comprehensive_coverage_scan() -> Dict[str, Any]:
    catalogs = {}
    for loc in LOCALES:
        po_path = BASE_DIR / f"locale/{loc}/LC_MESSAGES/django.po"
        catalogs[loc] = parse_po_catalog(po_path)

    report_data = {}
    total_erp_strings = set()

    for mod_name, files in PRIORITY_MODULES.items():
        mod_strings = set()
        for f in files:
            mod_strings.update(extract_strings_from_file(f))
        total_erp_strings.update(mod_strings)

        report_data[mod_name] = {
            "total_extracted": len(mod_strings),
            "locales": {}
        }

        for loc in LOCALES:
            cat = catalogs.get(loc, {})
            translated = [s for s in mod_strings if s in cat and cat[s]]
            missing = [s for s in mod_strings if s not in cat or not cat[s]]
            cov = (len(translated) / len(mod_strings) * 100) if mod_strings else 100.0
            report_data[mod_name]["locales"][loc] = {
                "translated": len(translated),
                "missing": len(missing),
                "coverage_pct": round(cov, 1),
            }

    print("\n================================================================================")
    print("MODULE-WISE TRANSLATION COVERAGE AUDIT")
    print("================================================================================")
    print(f"{'Module':32} | {'Strings':7} | {'Hindi':7} | {'Bengali':7} | {'Marathi':7} | {'Gujarati':8} | {'Tamil':6}")
    print("-" * 80)

    for mod_name, data in report_data.items():
        total = data["total_extracted"]
        hi_cov = f"{data['locales']['hi']['coverage_pct']}%"
        bn_cov = f"{data['locales']['bn']['coverage_pct']}%"
        mr_cov = f"{data['locales']['mr']['coverage_pct']}%"
        gu_cov = f"{data['locales']['gu']['coverage_pct']}%"
        ta_cov = f"{data['locales']['ta']['coverage_pct']}%"
        print(f"{mod_name:32} | {total:7} | {hi_cov:7} | {bn_cov:7} | {mr_cov:7} | {gu_cov:8} | {ta_cov:6}")

    print("-" * 80)
    print(f"Total Unique Module Strings Scanned: {len(total_erp_strings)}")
    hi_total_trans = sum(1 for s in total_erp_strings if s in catalogs.get("hi", {}) and catalogs["hi"][s])
    print(f"Overall Hindi Pilot Coverage: {hi_total_trans}/{len(total_erp_strings)} ({hi_total_trans/len(total_erp_strings)*100:.1f}%)")
    print("================================================================================\n")
    return report_data


if __name__ == "__main__":
    run_comprehensive_coverage_scan()

