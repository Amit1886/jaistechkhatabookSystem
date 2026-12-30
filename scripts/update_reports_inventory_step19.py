import os

path = r"C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem\docs\BILLENTRA_COMPLETE_REPORTS_INVENTORY.md"
with open(path, "r", encoding="utf-8") as f:
    text = f.read()

r12_old = "| R12 | Stock Summary | Inventory | `/reports/stock-summary/` | `reports:stock_summary` | `views.stock_summary` | `reports/stock_summary.html` | Search query `q` | Print, Excel, PDF | Dropdown actions (View, Edit, Delete) | Login required | **PASS** |"
r12_new = "| R12 | Stock Summary | Inventory | `/reports/stock-summary/` | `reports:stock_summary` | `views.stock_summary` | `reports/stock_summary.html` | Search query `q`, Category filter | Print, Excel, PDF | Product view, Product edit, Inventory ledger links | Login required | **PASS** |"

r13_old = "| R13 | Low Stock Alert | Inventory | `/reports/low-stock/` | `reports:low_stock` | `views.low_stock` | `reports/low_stock.html` | None | None (Missing) | Action buttons (Create PO, Compare, Mapping) | Login required | **PASS** (UI) / **PARTIAL** (Gaps) |"
r13_new = "| R13 | Low Stock Alert | Inventory | `/reports/low-stock/` | `reports:low_stock` | `views.low_stock` | `reports/low_stock.html` | Search query `q`, Category filter | Print, Excel, PDF | Product view, Supplier compare, PO modal | Login required | **PASS** |"

r26_old = "| R26 | Inventory Summary | Statutory / MIS | `/reports/inventory-summary/` | `reports:inventory_summary` | `views.inventory_summary` | `reports/modules/inventory_summary.html` | As-of date (`as_of`) | None (Missing) | Product links to `inventory_books` | `reports.inventory_summary` | **PARTIAL** (Extends `pc_universal.html`, `unified-filter-row`) |"
r26_new = "| R26 | Inventory Summary | Statutory / MIS | `/reports/inventory-summary/` | `reports:inventory_summary` | `views.inventory_summary` | `reports/modules/inventory_summary.html` | Warehouse, As-of date (`as_of`) | Print, Excel, PDF | Warehouse view, Product view, Inventory ledger links | `reports.inventory_summary` | **PASS** |"

r27_old = "| R27 | Inventory Books | Statutory / MIS | `/reports/inventory-books/` | `reports:inventory_books` | `views.inventory_books` | `reports/modules/inventory_books.html` | Product, Warehouse, Date range | None (Missing) | Static rows | `reports.inventory_books` | **PARTIAL** (Extends `pc_universal.html`, `unified-filter-row`) |"
r27_new = "| R27 | Inventory Books | Statutory / MIS | `/reports/inventory-books/` | `reports:inventory_books` | `views.inventory_books` | `reports/modules/inventory_books.html` | Product, Warehouse, Date range | Print, Excel, PDF | Warehouse view, Source reference badges | `reports.inventory_books` | **PASS** |"

assert r12_old in text, "r12_old not found"
assert r13_old in text, "r13_old not found"
assert r26_old in text, "r26_old not found"
assert r27_old in text, "r27_old not found"

text = text.replace(r12_old, r12_new).replace(r13_old, r13_new).replace(r26_old, r26_new).replace(r27_old, r27_new)

with open(path, "w", encoding="utf-8") as f:
    f.write(text)
print("Updated R12, R13, R26, R27 in reports inventory to PASS successfully!")

