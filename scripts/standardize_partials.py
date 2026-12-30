import pathlib

BASE = pathlib.Path(r"C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem")

REPLACEMENTS = [
    # Action buttons in tables
    ('class="btn unified-btn-outline btn-sm dropdown-toggle"', 'class="btn btn-sm btn-brand-outline dropdown-toggle"'),
    ('class="btn unified-btn-primary btn-sm"', 'class="btn btn-sm btn-brand"'),
    ('class="btn unified-btn-outline btn-sm"', 'class="btn btn-sm btn-brand-outline"'),
    # Status badges in rows
    ('<span class="badge bg-success">Accepted</span>', '<span class="ds-badge ds-badge-success">Accepted</span>'),
    ('<span class="badge bg-success">Completed</span>', '<span class="ds-badge ds-badge-success">Completed</span>'),
    ('<span class="badge bg-success">Sale</span>', '<span class="ds-badge ds-badge-purple">Sale</span>'),
    ('<span class="badge bg-warning text-dark">Pending</span>', '<span class="ds-badge ds-badge-warning">Pending</span>'),
    ('<span class="badge bg-warning text-dark">Partial</span>', '<span class="ds-badge ds-badge-warning">Partial</span>'),
    ('<span class="badge bg-warning text-dark">Purchase</span>', '<span class="ds-badge ds-badge-warning">Purchase</span>'),
    ('<span class="badge bg-danger">Rejected</span>', '<span class="ds-badge ds-badge-danger">Rejected</span>'),
    ('<span class="badge bg-secondary">', '<span class="ds-badge ds-badge-muted">'),
    ('<span class="badge bg-info">Customer</span>', '<span class="ds-badge ds-badge-purple">Customer</span>'),
    ('<span class="badge bg-primary">Supplier</span>', '<span class="ds-badge ds-badge-info">Supplier</span>'),
]

files = [
    "khataapp/templates/khataapp/partials/party_list_rows.html",
    "khataapp/templates/khataapp/partials/transaction_list_rows.html",
    "commerce/templates/commerce/partials/order_list_rows.html",
    "commerce/templates/commerce/partials/invoice_list_rows.html",
    "commerce/templates/commerce/partials/payment_list_rows.html",
    "commerce/templates/commerce/partials/product_list_rows.html",
    "commerce/templates/commerce/partials/warehouse_list_rows.html",
    "commerce/templates/commerce/partials/voucher_list_rows.html",
    "commerce/templates/commerce/partials/quotation_list_rows.html",
]

for rel_path in files:
    p = BASE / rel_path
    if not p.exists():
        print(f"NOT FOUND: {rel_path}")
        continue
    src = p.read_text(encoding="utf-8")
    orig = src
    for old, new in REPLACEMENTS:
        src = src.replace(old, new)
    if src != orig:
        p.write_text(src, encoding="utf-8")
        print(f"UPDATED: {rel_path}")
    else:
        print(f"UNCHANGED: {rel_path}")

print("Partial templates standardization complete.")

