"""
Standardize global templates/*.html files that use unified-* classes.
Also adds ds-page wrapper to key report/list templates.
"""
import pathlib

BASE = pathlib.Path(r"C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem")
TMPL = BASE / "templates"

UNIFIED_MAP = [
    ('class="btn unified-btn-primary"',   'class="btn btn-brand"'),
    ('class="btn unified-btn-outline"',   'class="btn btn-brand-outline"'),
    ('class="btn unified-btn-danger"',    'class="btn btn-danger"'),
    ('class="unified-list-header ',       'class="ds-toolbar '),
    ('class="unified-list-header"',       'class="ds-toolbar"'),
    ('class="unified-header ',            'class="ds-toolbar '),
    ('class="unified-header"',            'class="ds-toolbar"'),
    ('class="unified-subtitle"',          'class="ds-toolbar-subtitle text-muted small"'),
    ('class="unified-list-card"',         'class="ds-card"'),
    ('class="unified-list-body"',         'class="ds-card-body p-0"'),
    ('class="unified-filter-row ',        'class="ds-filter-bar '),
    ('class="unified-filter-row"',        'class="ds-filter-bar"'),
    ('class="unified-label"',             'class="form-label fw-semibold mb-1 small text-muted"'),
    (' unified-table ',                   ' ds-table '),
    (' unified-table"',                   ' ds-table"'),
    ('class="unified-table ',             'class="ds-table '),
    ('class="unified-table"',             'class="ds-table"'),
    (
        'class="container-fluid py-2 unified-list-screen"',
        'class="ds-page container-fluid py-2"'
    ),
]

changed = 0
skipped = 0
total = 0

for p in TMPL.rglob("*.html"):
    # Skip partials and print templates (don't add ds-page to them)
    name = p.name
    if name.startswith("_") or "pdf" in name or "print" in name:
        continue
    total += 1
    src = p.read_text(encoding="utf-8", errors="replace")
    orig = src
    for old, new in UNIFIED_MAP:
        src = src.replace(old, new)
    if src != orig:
        p.write_text(src, encoding="utf-8")
        changed += 1
    else:
        skipped += 1

print(f"Processed {total} templates: {changed} changed, {skipped} unchanged.")

