"""
Broad scan: standardize unified-* -> ds-* across all Django app template dirs.
Only scans known Django app directories, skipping flutter/build dirs.
"""
import pathlib, os

BASE = pathlib.Path(r"C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem")

UNIFIED_MAP = [
    ('class="btn unified-btn-primary"',   'class="btn btn-brand"'),
    ('class="btn unified-btn-outline"',   'class="btn btn-brand-outline"'),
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

# Scan only Django app template directories (those that have a templates/ subdir)
SKIP_APPS = {"flutter_app", "flutter_offline_billing_app", ".venv", "staticfiles", "static_root", "media", "node_modules"}

changed = 0
checked = 0

for app_dir in BASE.iterdir():
    if not app_dir.is_dir():
        continue
    if app_dir.name in SKIP_APPS or app_dir.name.startswith("."):
        continue
    tmpl_dir = app_dir / "templates"
    if not tmpl_dir.exists():
        continue
    for p in tmpl_dir.rglob("*.html"):
        if p.name.startswith("_"):
            continue
        name_l = p.stem.lower()
        if "pdf" in name_l or "print" in name_l:
            continue
        checked += 1
        try:
            src = p.read_text(encoding="utf-8", errors="replace")
        except Exception:
            continue
        orig = src
        for old, new in UNIFIED_MAP:
            src = src.replace(old, new)
        if src != orig:
            p.write_text(src, encoding="utf-8")
            changed += 1

print(f"Scanned {checked} templates across app dirs: {changed} updated.")
