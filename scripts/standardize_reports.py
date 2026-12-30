import pathlib
import re

base = pathlib.Path("templates/reports")

REPLACEMENTS = [
    # Card / wrappers
    (r'\bunified-report-card\b', 'ds-card'),
    (r'\bunified-report-header\b', 'ds-toolbar'),
    (r'\bunified-report-body\b', 'ds-card-body p-0'),
    (r'\bunified-report-screen\b', 'ds-page'),
    (r'\bunified-table-wrap\b', 'ds-table-wrap'),
    (r'\breport-summary-grid\b', 'ds-metric-grid row g-3'),
    (r'\breport-summary-card\b', 'ds-metric-card'),
    
    # Custom report buttons to standard ds/brand buttons
    (r'\bbtn-primary-small\b', 'btn btn-sm btn-brand'),
    (r'\bbtn-dark-small\b', 'btn btn-sm btn-brand-outline'),
    (r'\bunified-btn-outline\b', 'btn-brand-outline'),
    (r'\bunified-btn\b', 'btn-brand'),
]

modified_count = 0

for p in base.rglob("*.html"):
    src = p.read_text(encoding="utf-8", errors="replace")
    original = src
    for pattern, repl in REPLACEMENTS:
        src = re.sub(pattern, repl, src)
    
    if src != original:
        p.write_text(src, encoding="utf-8")
        modified_count += 1
        print(f"Standardized: {p}")

print(f"Total report templates standardized: {modified_count}")

