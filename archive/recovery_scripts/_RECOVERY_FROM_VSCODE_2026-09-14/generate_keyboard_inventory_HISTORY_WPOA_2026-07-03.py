#!/usr/bin/env python3
"""Generate a keyboard screen inventory for templates.

Scans `**/templates/**/*.html` files and records focusable elements and their order.
Writes `keyboard_inventory.json` at the repo root.
"""
import json
import re
from pathlib import Path
import os

ROOT = Path(__file__).resolve().parent.parent

IGNORE_DIRS = {"node_modules", "build", "dist", "staticfiles", "venv", "Lib", ".history", "__pycache__"}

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


def should_ignore(dirpath: Path):
    parts = {p.lower() for p in dirpath.parts}
    return any(ign.lower() in parts for ign in IGNORE_DIRS)


def main():
    out = []
    for dirpath, dirs, files in os.walk(ROOT):
        dirp = Path(dirpath)
        if should_ignore(dirp):
            # skip descending into ignored dirs
            dirs[:] = []
            continue
        # look for templates folder in this directory
        if "templates" not in dirp.parts:
            # still continue walking
            pass
        for fname in files:
            if not fname.lower().endswith(".html"):
                continue
            p = dirp / fname
            # quick check path contains /templates/
            if "templates" not in p.parts:
                continue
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
