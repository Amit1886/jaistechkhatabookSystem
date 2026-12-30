import os

path = r"C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem\docs\BILLENTRA_COMPLETE_REPORTS_INVENTORY.md"
with open(path, "r", encoding="utf-8") as f:
    text = f.read()

r01_old = "| R01 | All Transactions | Financial | `/reports/transactions/` | `reports:all_transactions` | `views.all_transactions` | `reports/all_transactions.html` | Date range (`from`, `to`) | None (Missing) | Static text (No view/edit link) | Login required | **PASS** (UI) / **PARTIAL** (Gaps) |"
r01_new = "| R01 | All Transactions | Financial | `/reports/transactions/` | `reports:all_transactions` | `views.all_transactions` | `reports/all_transactions.html` | Search, Party, Type, Mode, Date range | Print, Excel, PDF | Party view, Txn view/edit/delete | Login required | **PASS** |"

r02_old = "| R02 | Cash Book | Financial | `/reports/cash-book/` | `reports:cash_book` | `views.cash_book` | `reports/cash_book.html` | Date range (`from`, `to`) | None (Missing) | Static text (No view/edit link) | Login required | **PASS** (UI) / **PARTIAL** (Gaps) |"
r02_new = "| R02 | Cash Book | Financial | `/reports/cash-book/` | `reports:cash_book` | `views.cash_book` | `reports/cash_book.html` | Search, Party, Type (In/Out), Date range | Print, Excel, PDF | Party view, Cash view/edit/delete | Login required | **PASS** |"

r03_old = "| R03 | Day Book | Financial | `/reports/day-book/` | `reports:day_book` | `views.day_book` | `reports/day_book.html` | Specific date (`date`) | Print, Excel, PDF | Dropdown actions (View, Edit, Delete) | Login required | **PASS** |"
r03_new = "| R03 | Day Book | Financial | `/reports/day-book/` | `reports:day_book` | `views.day_book` | `reports/day_book.html` | Specific date, Search, Party, Type, Mode | Print, Excel, PDF | Party view, Txn view/edit/delete | Login required | **PASS** |"

r04_old = "| R04 | Voucher Report | Financial | `/reports/voucher-report/` | `reports:voucher_report` | `views.voucher_report` | `reports/voucher_report.html` | Date range (`from`, `to`) | None (Missing) | Static text (No view/edit link) | Login required | **PASS** (UI) / **PARTIAL** (Gaps) |"
r04_new = "| R04 | Voucher Report | Financial | `/reports/voucher-report/` | `reports:voucher_report` | `views.voucher_report` | `reports/voucher_report.html` | Search, Party, Type, Mode, Date range | Print, Excel, PDF | Voucher # link, Party view, Txn actions | Login required | **PASS** |"

assert r01_old in text, "r01_old not found"
assert r02_old in text, "r02_old not found"
assert r03_old in text, "r03_old not found"
assert r04_old in text, "r04_old not found"

text = text.replace(r01_old, r01_new).replace(r02_old, r02_new).replace(r03_old, r03_new).replace(r04_old, r04_new)

with open(path, "w", encoding="utf-8") as f:
    f.write(text)
print("Updated R01-R04 in BILLENTRA_COMPLETE_REPORTS_INVENTORY.md to PASS successfully!")

