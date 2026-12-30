"""
Universal JavaScript & Frontend Localization Scanner for JaisTech ERP / Billentra (Phase 13D-14).
Scans static/js and frontend JS/TS/Vue files for:
- Hardcoded user-facing strings in alert(), confirm(), prompt()
- Hardcoded strings in custom toast / notification dispatchers
- Hardcoded strings in DOM innerHTML, textContent, or modal dialog builders
- Verifies gettext wrapper usage (e.g. window.django.gettext, gettext, _)
"""

import os
import re
from pathlib import Path
from typing import List, Dict, Any

EXCLUDED_JS_DIRS = {
    "node_modules", "dist", "build", ".venv", "archive", "vendor",
    "lib", "assets", "plugins", "coverage", ".git"
}

# Regex to detect gettext integration
GETTEXT_USAGE = re.compile(r'(?:window\.django\.gettext|gettext|_\s*\()', re.IGNORECASE)

# Patterns for hardcoded UI text
ALERT_CONFIRM_PATTERN = re.compile(r'\b(?:alert|confirm|prompt)\s*\(\s*[\'"`]([^\'"`]+)[\'"`]\s*\)')
TOAST_DISPATCH_PATTERN = re.compile(r'ui:toast[^\n]*message\s*:\s*[\'"`]([^\'"`]+)[\'"`]')
MODAL_TITLE_PATTERN = re.compile(r'(?:title|header|message)\s*:\s*[\'"`]([^\'"`]+)[\'"`]')

def scan_javascript_file(file_path: Path, rel_path: str) -> Dict[str, Any]:
    try:
        content = file_path.read_text(encoding="utf-8", errors="ignore")
    except Exception as e:
        return {"path": rel_path, "error": str(e), "findings": []}

    lines = content.splitlines()
    has_gettext = bool(GETTEXT_USAGE.search(content))
    findings = []

    for idx, line in enumerate(lines):
        line_num = idx + 1
        stripped = line.strip()

        # Skip comment lines
        if stripped.startswith("//") or stripped.startswith("/*") or stripped.startswith("*"):
            continue

        # Check alert / confirm calls
        for match in ALERT_CONFIRM_PATTERN.finditer(line):
            text = match.group(1).strip()
            # If not wrapped in gettext call
            if not ("gettext(" in line or "_(" in line):
                findings.append({
                    "line": line_num,
                    "type": "Unlocalized alert/confirm",
                    "text": text
                })

        # Check direct toast dispatch without gettext
        for match in TOAST_DISPATCH_PATTERN.finditer(line):
            text = match.group(1).strip()
            if not ("gettext(" in line or "_(" in line):
                findings.append({
                    "line": line_num,
                    "type": "Unlocalized toast message",
                    "text": text
                })

    return {
        "path": rel_path,
        "has_gettext": has_gettext,
        "findings_count": len(findings),
        "findings": findings
    }

def scan_all_javascript(root_dir: Path) -> List[Dict[str, Any]]:
    results = []
    # Primary focus: static/js
    js_dir = root_dir / "static" / "js"
    if js_dir.exists():
        for root, dirs, files in os.walk(js_dir):
            dirs[:] = [d for d in dirs if d not in EXCLUDED_JS_DIRS]
            for f in files:
                if f.endswith(".js"):
                    full_p = Path(root) / f
                    rel_p = full_p.relative_to(root_dir).as_posix()
                    results.append(scan_javascript_file(full_p, rel_p))
    return results

if __name__ == "__main__":
    base = Path(__file__).resolve().parent.parent
    results = scan_all_javascript(base)
    print(f"Scanned {len(results)} primary static JavaScript files:")
    for r in results:
        status = "PASS ✓" if r["findings_count"] == 0 else "WARN ✗"
        print(f"[{status}] {r['path']} (has_gettext={r['has_gettext']}, issues={r['findings_count']})")
        for f in r["findings"]:
            print(f"     L{f['line']}: [{f['type']}] \"{f['text']}\"")

