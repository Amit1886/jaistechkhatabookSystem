import os
import glob
import re

BASE_DIR = r"C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem"
TEMPLATES_DIR = os.path.join(BASE_DIR, "templates", "reports")

def check_template(filepath):
    relpath = os.path.relpath(filepath, BASE_DIR).replace("\\", "/")
    with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
        content = f.read()

    extends_match = re.search(r"{%\s*extends\s*['\"]([^'\"]+)['\"]\s*%}", content)
    extends = extends_match.group(1) if extends_match else "NONE"

    has_ds_page = "ds-page" in content
    has_ds_card = "ds-card" in content
    has_ds_toolbar = "ds-toolbar" in content or "ds-filter" in content
    has_ds_table = "ds-table" in content
    has_table_wrap = "ds-table-wrap" in content or "table-responsive" in content
    has_export = "data-export" in content or "export" in content.lower() or "download" in content.lower() or "print" in content.lower()
    has_pagination = "pagination" in content or "page_obj" in content or "has_next" in content or "is_paginated" in content
    has_empty_state = "ds-empty" in content or "empty-state" in content or "no records" in content.lower() or "no data" in content.lower() or "{% empty %}" in content

    # Check for legacy tokens
    has_unified = "unified-" in content
    has_raw_tailwind = bool(re.search(r'class="[^"]*(?:bg-white|p-4|shadow|rounded-lg|flex-1|text-gray)[^"]*"', content))

    return {
        "template": relpath,
        "extends": extends,
        "ds_page": has_ds_page,
        "ds_card": has_ds_card,
        "ds_toolbar": has_ds_toolbar,
        "ds_table": has_ds_table,
        "table_wrap": has_table_wrap,
        "export": has_export,
        "pagination": has_pagination,
        "empty_state": has_empty_state,
        "legacy_unified": has_unified,
        "raw_tailwind": has_raw_tailwind,
    }

def main():
    templates = glob.glob(os.path.join(TEMPLATES_DIR, "**", "*.html"), recursive=True)
    print(f"Total report templates: {len(templates)}\n")
    results = [check_template(t) for t in sorted(templates)]
    
    for r in results:
        status = "PASS" if (r["ds_page"] and r["ds_card"] and r["ds_table"] and not r["legacy_unified"]) else "PARTIAL"
        print(f"[{status:7}] {r['template']:45} | Extends: {r['extends']:25} | ds_card: {r['ds_card']} | ds_table: {r['ds_table']} | export: {r['export']} | empty: {r['empty_state']}")

if __name__ == "__main__":
    main()

