"""
Standardize accounts, enterprise, settings, and whatsapp templates.
"""
import pathlib

BASE = pathlib.Path(r"C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem")

UNIFIED_MAP = [
    ('class="btn unified-btn-primary"',   'class="btn btn-brand"'),
    ('class="btn unified-btn-outline"',   'class="btn btn-brand-outline"'),
    ('class="unified-list-header ',       'class="ds-toolbar '),
    ('class="unified-list-header"',       'class="ds-toolbar"'),
    ('class="unified-subtitle"',          'class="ds-toolbar-subtitle text-muted small"'),
    ('class="unified-list-card"',         'class="ds-card"'),
    ('class="unified-list-body"',         'class="ds-card-body p-0"'),
    ('class="unified-filter-row ',        'class="ds-filter-bar '),
    ('class="unified-filter-row"',        'class="ds-filter-bar"'),
    ('class="unified-label"',             'class="form-label fw-semibold mb-1 small text-muted"'),
    (' unified-table"',                   ' ds-table"'),
    ('class="unified-table"',             'class="ds-table"'),
    (
        'class="container-fluid py-2 unified-list-screen"',
        'class="ds-page container-fluid py-2"'
    ),
]

SKIP_NAMES = {"pdf", "print", "receipt"}

APP_DIRS = [
    "accounts",
    "enterprise_control_center",
    "enterprise_control",
    "whatsapp",
    "marketing",
    "leads",
    "analytics",
    "enterprise_analytics",
    "enterprise_bi",
    "smart_bi",
    "smart_dashboard",
    "pos",
    "video_studio",
    "support",
    "notifications",
]

changed = 0
checked = 0

for app_name in APP_DIRS:
    tmpl_dir = BASE / app_name / "templates"
    if not tmpl_dir.exists():
        continue
    for p in tmpl_dir.rglob("*.html"):
        if p.name.startswith("_"):
            continue
        if any(s in p.stem.lower() for s in SKIP_NAMES):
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

print(f"Scanned {checked} templates in {len(APP_DIRS)} apps: {changed} updated.")

