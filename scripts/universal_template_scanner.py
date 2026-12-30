"""
Universal Template Localization Scanner for JaisTech ERP / Billentra (Phase 13D-14).
Scans user-facing Django templates for:
- Missing {% load i18n %}
- Hardcoded English headings, buttons, table headers, labels, placeholders, empty states, tooltips
- Line numbers and exact strings
- Ignores false positives (Django tags, code, technical variables, CSS, JS blocks)
"""

import os
import re
from pathlib import Path
from typing import List, Dict, Any, Tuple

# Approved business acronyms / technical terms that do not require translation
APPROVED_TERMS = {
    "GST", "GSTIN", "CGST", "SGST", "IGST", "SKU", "HSN", "SAC", "PAN",
    "UPI", "VPA", "QR", "POS", "ERP", "ID", "IP", "URL", "SMS", "PDF",
    "CSV", "API", "JSON", "XML", "HTML", "CSS", "JS", "OK", "B/F", "C/F",
    "Billentra", "JaisTech", "Khatapro", "NEFT", "RTGS", "IMPS"
}

# Directories to skip entirely
EXCLUDED_DIRS = {
    "archive", ".venv", "artifacts", "flutter_offline_billing_app",
    "build", ".git", ".idea", "node_modules", "static", "media"
}

def is_technical_or_code(text: str) -> bool:
    """Checks if a string is technical code or variable rather than user-facing text."""
    s = text.strip()
    if not s:
        return True
    if s in APPROVED_TERMS:
        return True
    # Digits and symbols only
    if re.match(r'^[\d\s\.,\-\–\/\\:;\|\(\)\[\]\{\}\<\>#@\+\*₹$€%&!?"\']+$', s):
        return True
    # Looks like a variable or technical token: foo_bar, someVar, camelCase, kebab-case
    if re.match(r'^[a-z]+[a-zA-Z0-9_\-\.]*$', s) and " " not in s:
        return True
    # HTML tag or entity or template bracket
    if s.startswith("{%") or s.startswith("{{") or s.startswith("&") or s.endswith(";"):
        return True
    return False

def scan_template_file(file_path: Path, rel_path: str) -> Dict[str, Any]:
    """Scans a single template file for localization health and untranslated strings."""
    try:
        content = file_path.read_text(encoding="utf-8", errors="ignore")
    except Exception as e:
        return {"error": str(e), "path": rel_path, "findings": [], "is_compliant": False}

    lines = content.splitlines()
    has_i18n = ("{% load i18n %}" in content) or ("load i18n" in content)
    trans_tags = len(re.findall(r'{%\s*trans\s+[\'"](.*?)[\'"]\s*%}', content))
    blocktrans_tags = len(re.findall(r'{%\s*blocktrans', content))
    
    findings: List[Dict[str, Any]] = []

    in_script = False
    in_style = False

    for idx, line in enumerate(lines):
        line_num = idx + 1
        stripped = line.strip()

        if "<script" in stripped.lower():
            in_script = True
        if "</script>" in stripped.lower():
            in_script = False
            continue
        if "<style" in stripped.lower():
            in_style = True
        if "</style>" in stripped.lower():
            in_style = False
            continue
        if in_script or in_style:
            continue

        # Ignore comments
        if stripped.startswith("{#") or stripped.startswith("<!--"):
            continue

        # 1. Heading tags: <h1>...</h1> through <h6>...</h6>
        for h_match in re.finditer(r'<h([1-6])[^>]*>(.*?)</h\1>', line, re.IGNORECASE):
            h_text = h_match.group(2).strip()
            pure_text = re.sub(r'<[^>]+>', '', h_text).strip()
            if pure_text and not pure_text.startswith("{%") and not is_technical_or_code(pure_text):
                findings.append({
                    "line": line_num,
                    "element": f"<h{h_match.group(1)}>",
                    "text": pure_text,
                    "type": "Hardcoded Heading"
                })

        # 2. Table headers: <th...>...</th>
        for th_match in re.finditer(r'<th[^>]*>(.*?)</th>', line, re.IGNORECASE):
            th_text = re.sub(r'<[^>]+>', '', th_match.group(1)).strip()
            if th_text and not th_text.startswith("{%") and not is_technical_or_code(th_text):
                findings.append({
                    "line": line_num,
                    "element": "<th>",
                    "text": th_text,
                    "type": "Hardcoded Table Header"
                })

        # 3. Buttons: <button...>...</button>
        for btn_match in re.finditer(r'<button[^>]*>(.*?)</button>', line, re.IGNORECASE):
            btn_text = re.sub(r'<[^>]+>', '', btn_match.group(1)).strip()
            if btn_text and not btn_text.startswith("{%") and not is_technical_or_code(btn_text):
                findings.append({
                    "line": line_num,
                    "element": "<button>",
                    "text": btn_text,
                    "type": "Hardcoded Button"
                })

        # 4. Filter labels: <label...>...</label>
        for lbl_match in re.finditer(r'<label[^>]*>(.*?)</label>', line, re.IGNORECASE):
            lbl_text = re.sub(r'<[^>]+>', '', lbl_match.group(1)).strip()
            if lbl_text and not lbl_text.startswith("{%") and not is_technical_or_code(lbl_text):
                findings.append({
                    "line": line_num,
                    "element": "<label>",
                    "text": lbl_text,
                    "type": "Hardcoded Label"
                })

        # 5. Placeholders: placeholder="..."
        for ph_match in re.finditer(r'placeholder=[\'"]([^\'"]+)[\'"]', line, re.IGNORECASE):
            ph_text = ph_match.group(1).strip()
            if ph_text and not ph_text.startswith("{%") and not is_technical_or_code(ph_text):
                findings.append({
                    "line": line_num,
                    "element": "placeholder",
                    "text": ph_text,
                    "type": "Hardcoded Placeholder"
                })

        # 6. Accessible attributes: aria-label="..." or title="..."
        for tip_match in re.finditer(r'(?:title|aria-label)=[\'"]([^\'"]+)[\'"]', line, re.IGNORECASE):
            tip_text = tip_match.group(1).strip()
            if tip_text and not tip_text.startswith("{%") and not is_technical_or_code(tip_text):
                findings.append({
                    "line": line_num,
                    "element": "title/aria-label",
                    "text": tip_text,
                    "type": "Hardcoded Accessible Text"
                })

    is_compliant = (len(findings) == 0) and (has_i18n or trans_tags == 0)
    return {
        "path": rel_path,
        "has_i18n": has_i18n,
        "trans_tags_count": trans_tags,
        "blocktrans_tags_count": blocktrans_tags,
        "findings_count": len(findings),
        "findings": findings,
        "is_compliant": is_compliant
    }

def scan_all_templates(root_dir: Path) -> List[Dict[str, Any]]:
    """Walks the directory safely avoiding deep or broken paths."""
    results = []
    for root, dirs, files in os.walk(root_dir):
        # prune unwanted dirs in-place
        dirs[:] = [d for d in dirs if d not in EXCLUDED_DIRS and not d.startswith(".")]
        for f in files:
            if f.endswith(".html"):
                full_path = Path(root) / f
                rel_path = full_path.relative_to(root_dir).as_posix()
                res = scan_template_file(full_path, rel_path)
                results.append(res)
    return results

if __name__ == "__main__":
    base = Path(__file__).resolve().parent.parent
    results = scan_all_templates(base)
    compliant = [r for r in results if r.get("is_compliant")]
    non_compliant = [r for r in results if not r.get("is_compliant")]
    print(f"Scanned {len(results)} live templates:")
    print(f"  Compliant templates: {len(compliant)}")
    print(f"  Templates with findings / missing i18n: {len(non_compliant)}")
    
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
    
    print("\n--- Compliance on Phase 13D-13 Remediated Templates ---")
    rem_results = [r for r in results if r["path"] in remediated_19]
    for r in rem_results:
        status = "PASS ✓" if r["is_compliant"] else "WARN ✗"
        print(f"[{status}] {r['path']} (trans_tags={r['trans_tags_count']}, findings={r['findings_count']})")
        if r["findings"]:
            for f in r["findings"][:3]:
                print(f"     L{f['line']}: [{f['type']}] \"{f['text']}\"")
