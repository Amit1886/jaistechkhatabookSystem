"""
Missing Translation & Localization Coverage Audit Script
Scans pilot templates and navigation modules for gettext strings and compares against locale/hi/LC_MESSAGES/django.po
"""

import re
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

TARGET_TEMPLATES = [
    BASE_DIR / "accounts/templates/accounts/login.html",
    BASE_DIR / "templates/core/base_ui.html",
    BASE_DIR / "templates/core/sidebar.html",
    BASE_DIR / "templates/pos/terminal.html",
    BASE_DIR / "commerce/templates/commerce/invoice_print.html",
]

TARGET_PYTHON = [
    BASE_DIR / "core/templatetags/enterprise_navigation.py",
]

PO_FILE = BASE_DIR / "locale/hi/LC_MESSAGES/django.po"


def parse_po_catalog(po_path):
    catalog = {}
    if not po_path.exists():
        return catalog
    current_msgid = None
    with open(po_path, 'r', encoding='utf-8') as f:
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


def extract_template_strings(file_path):
    strings = set()
    if not file_path.exists():
        return strings
    content = file_path.read_text(encoding='utf-8')
    # Match {% trans "..." %} or {% trans '...' %}
    matches = re.findall(r'{%\s*trans\s+[\'"]([^\'"]+)[\'"]\s*%}', content)
    for m in matches:
        strings.add(m.strip())
    # Match _("...") or _('...')
    py_matches = re.findall(r'_\([\'"]([^\'"]+)[\'"]\)', content)
    for m in py_matches:
        strings.add(m.strip())
    return strings


def extract_python_strings(file_path):
    strings = set()
    if not file_path.exists():
        return strings
    content = file_path.read_text(encoding='utf-8')
    matches = re.findall(r'(?:gettext_trans|gettext|_)\s*\(\s*[\'"]([^\'"]+)[\'"]\s*\)', content)
    for m in matches:
        strings.add(m.strip())
    return strings


def main():
    po_catalog = parse_po_catalog(PO_FILE)
    print(f"Total entries in Hindi catalog: {len(po_catalog)}")

    all_scanned_strings = set()
    file_breakdown = {}

    for tpl in TARGET_TEMPLATES:
        s = extract_template_strings(tpl)
        file_breakdown[tpl.name] = s
        all_scanned_strings.update(s)

    for py in TARGET_PYTHON:
        s = extract_python_strings(py)
        file_breakdown[py.name] = s
        all_scanned_strings.update(s)

    print("\n--- Per File Extraction ---")
    for fname, str_set in file_breakdown.items():
        present = [x for x in str_set if x in po_catalog and po_catalog[x]]
        missing = [x for x in str_set if x not in po_catalog or not po_catalog[x]]
        cov = (len(present) / len(str_set) * 100) if str_set else 100.0
        print(f"{fname:35}: Total {len(str_set):2} | Translated {len(present):2} | Missing {len(missing):2} | Coverage: {cov:.1f}%")
        if missing:
            print(f"   Missing: {missing}")

    total_unique = len(all_scanned_strings)
    total_translated = len([x for x in all_scanned_strings if x in po_catalog and po_catalog[x]])
    total_missing = [x for x in all_scanned_strings if x not in po_catalog or not po_catalog[x]]
    overall_cov = (total_translated / total_unique * 100) if total_unique else 100.0

    print("\n--- Overall Pilot Summary ---")
    print(f"Total Unique Scanned Strings: {total_unique}")
    print(f"Translated in Catalog       : {total_translated}")
    print(f"Missing from Catalog        : {len(total_missing)}")
    print(f"Pilot Localization Coverage : {overall_cov:.1f}%")


if __name__ == '__main__':
    main()

