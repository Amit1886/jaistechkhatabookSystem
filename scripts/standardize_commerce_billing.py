"""
Comprehensive frontend standardization — applies ds-* classes to commerce, billing, reports, and other modules.
Uses the same unified->ds mapping as khataapp standardizer.
"""
import pathlib

BASE = pathlib.Path(r"C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem")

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
    ('class="badge badge-credit"',        'class="ds-badge ds-badge-success"'),
    ('class="badge badge-debit"',         'class="ds-badge ds-badge-danger"'),
    ('class="badge badge-pending"',       'class="ds-badge ds-badge-warning"'),
    ('class="badge badge-accepted"',      'class="ds-badge ds-badge-success"'),
    ('class="badge badge-completed"',     'class="ds-badge ds-badge-success"'),
    ('class="badge badge-cancelled"',     'class="ds-badge ds-badge-muted"'),
    ('class="badge badge-rejected"',      'class="ds-badge ds-badge-danger"'),
    ('class="badge badge-partial"',       'class="ds-badge ds-badge-info"'),
    ('class="badge badge-fulfilled"',     'class="ds-badge ds-badge-success"'),
    ('class="unified-list-screen"',       'class="ds-page unified-list-screen"'),
    ('unified-list-screen" ',             'ds-page unified-list-screen" '),
    # page wrapper
    (
        'class="container-fluid py-2 unified-list-screen"',
        'class="ds-page container-fluid py-2"'
    ),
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


# Commerce
COMMERCE = [
    "commerce/templates/commerce/partials/order_list_page.html",
    "commerce/templates/commerce/order_list.html",
    "commerce/templates/commerce/orders/order_list.html",
    "commerce/templates/commerce/product_list.html",
    "commerce/templates/commerce/warehouse_list.html",
    "commerce/templates/commerce/invoice_list.html",
    "commerce/templates/commerce/invoice_list_rows.html",
    "commerce/templates/commerce/payment_list.html",
    "commerce/templates/commerce/quotation_list.html",
    "commerce/templates/commerce/quotation_list_page.html",
    "commerce/templates/commerce/purchase_order_list.html",
    "commerce/templates/commerce/sales_order_list.html",
    "commerce/templates/commerce/stock_list.html",
    "commerce/templates/commerce/coupon_list.html",
    "commerce/templates/commerce/voucher_list.html",
    "commerce/templates/commerce/dashboard.html",
]

# Billing
BILLING = [
    "billing/templates/billing/invoice_list.html",
    "billing/templates/billing/payment_list.html",
    "billing/templates/billing/subscription_list.html",
    "billing/templates/billing/plan_list.html",
]

# Reports
REPORTS_DIR = BASE / "reports" / "templates"
if REPORTS_DIR.exists():
    REPORTS = [
        str(f.relative_to(BASE))
        for f in REPORTS_DIR.rglob("*.html")
    ]
else:
    REPORTS = []

# Ledger
LEDGER = [
    "ledger/templates/ledger/account_list.html",
    "ledger/templates/ledger/journal_list.html",
    "ledger/templates/ledger/ledger_report.html",
]

# Inventory
INVENTORY = [
    "inventory/templates/inventory/product_list.html",
    "inventory/templates/inventory/stock_list.html",
    "inventory/templates/inventory/warehouse_list.html",
]

ALL = COMMERCE + BILLING + REPORTS + LEDGER + INVENTORY

print(f"Processing {len(ALL)} templates...")
for t in ALL:
    standardize(t)

print("\nMulti-module standardization done.")

