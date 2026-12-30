"""
Standardize khataapp templates to ds-* design system.
Maps unified-* classes to ds-* equivalents without breaking AJAX behaviour.
"""
import pathlib

BASE = pathlib.Path(r"C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem")

# Common unified->ds mapping (order matters — specific before general)
UNIFIED_MAP = [
    # Buttons
    ('class="btn unified-btn-primary"',   'class="btn btn-brand"'),
    ('class="btn unified-btn-outline"',   'class="btn btn-brand-outline"'),
    # Header / hero
    ('class="unified-list-header',        'class="ds-toolbar'),
    ('class="unified-header',             'class="ds-toolbar'),
    ('class="unified-subtitle"',          'class="ds-toolbar-subtitle text-muted small"'),
    # Card
    ('class="unified-list-card"',         'class="ds-card"'),
    # Body
    ('class="unified-list-body"',         'class="ds-card-body p-0"'),
    # Filter row
    ('class="unified-filter-row',         'class="ds-filter-bar'),
    # Label
    ('class="unified-label"',             'class="form-label fw-semibold mb-1 small text-muted"'),
    # Table
    (' unified-table',                    ' ds-table'),
    ('class="unified-table',              'class="ds-table'),
    # Badge status (generic)
    ('class="badge badge-credit"',        'class="ds-badge ds-badge-success"'),
    ('class="badge badge-debit"',         'class="ds-badge ds-badge-danger"'),
    # Screen wrapper - just add ds-page alongside
    ('class="container-fluid py-2 unified-list-screen"', 'class="ds-page container-fluid py-2 unified-list-screen"'),
]


def standardize(rel_path):
    p = BASE / rel_path
    if not p.exists():
        print(f"SKIP: {rel_path}")
        return
    src = p.read_text(encoding="utf-8")
    orig = src
    for old, new in UNIFIED_MAP:
        src = src.replace(old, new)
    if src != orig:
        p.write_text(src, encoding="utf-8")
        print(f"OK:   {rel_path}")
    else:
        print(f"NCHG: {rel_path}")


templates = [
    "khataapp/templates/khataapp/transaction_list.html",
    "khataapp/templates/khataapp/transaction_view.html",
    "khataapp/templates/khataapp/transaction_edit.html",
    "khataapp/templates/khataapp/add_transaction.html",
    "khataapp/templates/khataapp/party_list.html",
    "khataapp/templates/khataapp/party_view.html",
    "khataapp/templates/khataapp/add_party.html",
    "khataapp/templates/khataapp/edit_party.html",
    "khataapp/templates/khataapp/account_dashboard.html",
    "khataapp/templates/khataapp/supplier_dashboard.html",
    "khataapp/templates/khataapp/supplier_detail.html",
    "khataapp/templates/khataapp/transaction_bulk_upload.html",
    "khataapp/templates/khataapp/party_bulk_upload.html",
    "khataapp/templates/khataapp/credit_report.html",
    "khataapp/templates/khataapp/agent_list.html",
]

for t in templates:
    standardize(t)

print("\nkhataapp templates done.")

