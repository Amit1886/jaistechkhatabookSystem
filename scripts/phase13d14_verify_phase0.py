import os
import re
from pathlib import Path

BASE_DIR = Path(r"c:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem")

remediated_19 = [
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
    "templates/company/overview.html"
]

print("=== VERIFYING 19 REMEDIATED TEMPLATES ===")
all_exist = True
total_trans_tags = 0
for rel_path in remediated_19:
    p = BASE_DIR / rel_path
    if not p.exists():
        print(f"MISSING: {rel_path}")
        all_exist = False
        continue
    content = p.read_text(encoding="utf-8", errors="ignore")
    has_i18n = ("{% load i18n %}" in content) or ("load i18n" in content)
    trans_tags = len(re.findall(r'{%\s*trans\s+[\'"](.*?)[\'"]\s*%}', content))
    total_trans_tags += trans_tags
    print(f"OK ({'i18n✓' if has_i18n else 'i18n✗'}, trans={trans_tags:2d}): {rel_path}")

print(f"\nAll 19 templates exist: {all_exist}")
print(f"Total trans tags in 19 templates: {total_trans_tags}")

print("\n=== VERIFYING PO / MO CATALOGS ===")
locales = ["hi", "mr", "gu", "en"]
for loc in locales:
    po_file = BASE_DIR / "locale" / loc / "LC_MESSAGES" / "django.po"
    mo_file = BASE_DIR / "locale" / loc / "LC_MESSAGES" / "django.mo"
    if po_file.exists():
        po_content = po_file.read_text(encoding="utf-8", errors="ignore")
        msgids = re.findall(r'^msgid\s+"(.*)"', po_content, flags=re.MULTILINE)
        non_empty_msgids = [m for m in msgids if m.strip()]
        po_mtime = po_file.stat().st_mtime
        mo_mtime = mo_file.stat().st_mtime if mo_file.exists() else 0
        mo_size = mo_file.stat().st_size if mo_file.exists() else 0
        is_synced = mo_file.exists() and (mo_mtime >= po_mtime - 5)
        print(f"[{loc.upper()}] PO entries: {len(non_empty_msgids)}, MO exists: {mo_file.exists()}, MO size: {mo_size} B, In Sync: {is_synced}")
    else:
        print(f"[{loc.upper()}] PO file not found at {po_file}")

