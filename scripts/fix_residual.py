import pathlib
import re

ROOT = pathlib.Path(".")
APP_DIRS = ["templates", "commerce/templates", "crm/templates", "khataapp/templates", "billing/templates", "ledger/templates"]

REPLACEMENTS = [
    (r'\bunified-table-wrap\b', 'ds-table-wrap'),
    (r'\bunified-btn-outline\b', 'btn-brand-outline'),
    (r'\bunified-btn\b', 'btn-brand'),
]

count = 0
for d in APP_DIRS:
    p_dir = ROOT / d
    if not p_dir.exists():
        continue
    for p in p_dir.rglob("*.html"):
        src = p.read_text(encoding="utf-8", errors="replace")
        orig = src
        for pat, rep in REPLACEMENTS:
            src = re.sub(pat, rep, src)
        if src != orig:
            p.write_text(src, encoding="utf-8")
            count += 1
            print(f"Fixed: {p}")

print(f"Total residual templates fixed: {count}")

