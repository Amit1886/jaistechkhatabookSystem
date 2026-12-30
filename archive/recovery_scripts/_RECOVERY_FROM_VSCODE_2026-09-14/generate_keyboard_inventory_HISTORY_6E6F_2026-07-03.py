#!/usr/bin/env python3
"""Generate a keyboard screen inventory for templates.

Scans `**/templates/**/*.html` files and records focusable elements and their order.
Writes `keyboard_inventory.json` at the repo root.
"""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

TEMPLATE_GLOB = "**/templates/**/*.html"

FOCUSABLE_PATTERNS = [
    r"<input\b",
    r"<select\b",
    r"<textarea\b",
    r"<button\b",
    r"<a\b",
    r"tabindex\s*=",
    r"role\s*=\s*[\"']button[\"']",
]


def scan_file(path: Path):
    txt = path.read_text(encoding="utf-8", errors="ignore")
    entries = []
    # naive line-by-line scan capturing first occurrence context
    lines = txt.splitlines()
    for i, line in enumerate(lines):
        for patt in FOCUSABLE_PATTERNS:
            if re.search(patt, line, flags=re.IGNORECASE):
                entries.append({
                    "line": i + 1,
                    "snippet": line.strip()[:200],
                    "pattern": patt,
                })
                break
    return entries


def main():
    out = []
    for p in ROOT.glob(TEMPLATE_GLOB):
        try:
            rel = p.relative_to(ROOT)
        except Exception:
            rel = p
        items = scan_file(p)
        out.append({
            "template": str(rel).replace("\\", "/"),
            "focusable_count": len(items),
            "items_sample": items[:20],
        })

    out_path = ROOT / "keyboard_inventory.json"
    out_path.write_text(json.dumps({"scanned_at": __import__('datetime').datetime.utcnow().isoformat()+"Z", "screens": out}, indent=2))
    print("Written:", out_path)


if __name__ == "__main__":
    main()
