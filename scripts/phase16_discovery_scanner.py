"""
Phase 13D-16 Deep Discovery & Gap Inventory Scanner
Scans:
1. Forms across apps (ModelForm, Form, labels, placeholders, help_text, error_messages)
2. Print and document templates (PDF/thermal/A4/print preview)
3. Download/export services (CSV, Excel, PDF headers)
4. Share/public views & templates (WhatsApp templates, shared invoice links)
5. JavaScript alert/confirm/modal/toast strings
"""
import os
import re
import json

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

results = {
    "forms": [],
    "print_templates": [],
    "export_services": [],
    "share_views": [],
    "js_dialogs": []
}

# 1. Scan Python Form definitions
form_pattern = re.compile(r'(label|help_text|placeholder|empty_label)\s*=\s*([\'"][^\'"]+[\'"])')
trans_pattern = re.compile(r'_\s*\(')

for root, dirs, files in os.walk(BASE_DIR):
    if any(p in root for p in [".venv", "node_modules", ".git", "archive", "build", "dist"]):
        continue
    for f in files:
        if f.endswith("forms.py") or f.endswith("_form.py") or "forms" in root.split(os.sep):
            if f.endswith(".py"):
                fpath = os.path.join(root, f)
                rel_path = os.path.relpath(fpath, BASE_DIR)
                try:
                    with open(fpath, "r", encoding="utf-8", errors="ignore") as fh:
                        lines = fh.readlines()
                    for idx, line in enumerate(lines, 1):
                        matches = form_pattern.findall(line)
                        for m_type, m_val in matches:
                            # Check if wrapped in _(...)
                            if not re.search(r'_\s*\(\s*' + re.escape(m_val), line):
                                val_clean = m_val.strip("'\"")
                                if val_clean and len(val_clean) > 1 and not val_clean.startswith("{{"):
                                    results["forms"].append({
                                        "file": rel_path,
                                        "line": idx,
                                        "attribute": m_type,
                                        "text": val_clean
                                    })
                except Exception as e:
                    pass

# 2. Scan Print & Document Templates
for root, dirs, files in os.walk(BASE_DIR):
    if any(p in root for p in [".venv", "node_modules", ".git", "archive", "build", "dist"]):
        continue
    for f in files:
        if f.endswith(".html"):
            lower_name = f.lower()
            if any(k in lower_name for k in ["print", "receipt", "voucher", "invoice", "slip", "bill", "thermal", "export"]):
                fpath = os.path.join(root, f)
                rel_path = os.path.relpath(fpath, BASE_DIR)
                try:
                    with open(fpath, "r", encoding="utf-8", errors="ignore") as fh:
                        content = fh.read()
                    # Check if {% load i18n %} is present
                    has_i18n = "{% load i18n %}" in content
                    # Simple count of untranslated text candidates (e.g., <th>Text</th> or <td>Text</td>)
                    untrans_tags = re.findall(r'<(th|h1|h2|h3|h4|button|label|span)[^>]*>([A-Za-z0-9\s,\.:\-]{3,40})</\1>', content)
                    clean_tags = [t[1].strip() for t in untrans_tags if not t[1].strip().startswith("{%") and not t[1].strip().startswith("{{")]
                    results["print_templates"].append({
                        "file": rel_path,
                        "has_i18n": has_i18n,
                        "untranslated_samples": clean_tags[:5],
                        "total_untranslated_samples": len(clean_tags)
                    })
                except Exception as e:
                    pass

# 3. Scan Export Services (CSV / Excel / PDF)
for root, dirs, files in os.walk(BASE_DIR):
    if any(p in root for p in [".venv", "node_modules", ".git", "archive", "build", "dist"]):
        continue
    for f in files:
        if f.endswith(".py"):
            lower_name = f.lower()
            if any(k in lower_name for k in ["export", "excel", "csv", "pdf", "report_service"]):
                fpath = os.path.join(root, f)
                rel_path = os.path.relpath(fpath, BASE_DIR)
                try:
                    with open(fpath, "r", encoding="utf-8", errors="ignore") as fh:
                        content = fh.read()
                    # Look for headers = [...] or writer.writerow([...])
                    header_matches = re.findall(r'(headers|columns|header_row)\s*=\s*\[([^\]]+)\]', content, re.IGNORECASE)
                    results["export_services"].append({
                        "file": rel_path,
                        "has_header_definition": len(header_matches) > 0,
                        "has_gettext": "gettext" in content
                    })
                except Exception as e:
                    pass

# 4. Scan Share Views & Templates
for root, dirs, files in os.walk(BASE_DIR):
    if any(p in root for p in [".venv", "node_modules", ".git", "archive", "build", "dist"]):
        continue
    for f in files:
        lower_name = f.lower()
        if any(k in lower_name for k in ["share", "public", "whatsapp"]):
            fpath = os.path.join(root, f)
            rel_path = os.path.relpath(fpath, BASE_DIR)
            results["share_views"].append({
                "file": rel_path,
                "is_template": f.endswith(".html"),
                "is_python": f.endswith(".py")
            })

# 5. Scan JS Dialogs (alert, confirm, prompt)
for root, dirs, files in os.walk(os.path.join(BASE_DIR, "static", "js")):
    for f in files:
        if f.endswith(".js"):
            fpath = os.path.join(root, f)
            rel_path = os.path.relpath(fpath, BASE_DIR)
            try:
                with open(fpath, "r", encoding="utf-8", errors="ignore") as fh:
                    lines = fh.readlines()
                for idx, line in enumerate(lines, 1):
                    dialog_match = re.search(r'\b(alert|confirm|prompt)\s*\(\s*([\'"][^\'"]+[\'"])', line)
                    if dialog_match:
                        msg = dialog_match.group(2).strip("'\"")
                        results["js_dialogs"].append({
                            "file": rel_path,
                            "line": idx,
                            "type": dialog_match.group(1),
                            "text": msg
                        })
            except Exception as e:
                pass

print(f"Total Untranslated Form Attributes Found: {len(results['forms'])}")
print(f"Total Print & Document Templates Scanned: {len(results['print_templates'])}")
print(f"Total Export Services Scanned: {len(results['export_services'])}")
print(f"Total Share Views/Templates Scanned: {len(results['share_views'])}")
print(f"Total JS Dialogs with Hardcoded Strings: {len(results['js_dialogs'])}")

out_file = os.path.join(BASE_DIR, "scripts", "phase16_discovery_results.json")
with open(out_file, "w", encoding="utf-8") as out:
    json.dump(results, out, indent=2)

print(f"Results written to {out_file}")

