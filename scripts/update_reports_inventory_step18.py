import os

path = r"C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem\docs\BILLENTRA_COMPLETE_REPORTS_INVENTORY.md"
with open(path, "r", encoding="utf-8") as f:
    text = f.read()

r09_old = "| R09 | Sales Report | Sales | `/reports/sales/` | `reports:sales_report` | `views.sales_report` | `reports/sales_report.html` | Date range (`from`, `to`) | Print, Excel, PDF | Dropdown actions (View, Edit, Delete) | Login required | **PARTIAL** (`unified-summary-row`) |"
r09_new = "| R09 | Sales Report | Sales | `/reports/sales/` | `reports:sales_report` | `views.sales_report` | `reports/sales_report.html` | Search, Customer, Mode, Date range | Print, Excel, PDF | Party view, Txn actions (View, Edit, Delete) | Login required | **PASS** |"

r10_old = "| R10 | Purchase Report | Purchase | `/reports/purchase/` | `reports:purchase_report` | `views.purchase_report` | `reports/purchase_report.html` | Date range (`from`, `to`) | Print, Excel, PDF | Dropdown actions (View, Edit, Delete) | Login required | **PARTIAL** (`unified-summary-row`) |"
r10_new = "| R10 | Purchase Report | Purchase | `/reports/purchase/` | `reports:purchase_report` | `views.purchase_report` | `reports/purchase_report.html` | Search, Supplier, Mode, Date range | Print, Excel, PDF | Party view, Txn actions (View, Edit, Delete) | Login required | **PASS** |"

r11_old = "| R11 | Quotation Report | Sales | `/reports/quotations/` | `reports:quotation_report` | `views.quotation_report` | `reports/quotation_report.html` | Party, Status, Date range | Print, Excel, PDF | Direct link (`commerce:quotation_detail`) | Login required | **PARTIAL** (`unified-summary-row`) |"
r11_new = "| R11 | Quotation Report | Sales | `/reports/quotations/` | `reports:quotation_report` | `views.quotation_report` | `reports/quotation_report.html` | Search, Party, Status, Date range | Print, Excel, PDF | Quotation # detail link, Party view | Login required | **PASS** |"

assert r09_old in text, "r09_old not found"
assert r10_old in text, "r10_old not found"
assert r11_old in text, "r11_old not found"

text = text.replace(r09_old, r09_new).replace(r10_old, r10_new).replace(r11_old, r11_new)

with open(path, "w", encoding="utf-8") as f:
    f.write(text)
print("Updated R09, R10, R11 in reports inventory to PASS successfully!")

