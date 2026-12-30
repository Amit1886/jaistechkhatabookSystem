import os

path = r"C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem\docs\BILLENTRA_COMPLETE_REPORTS_INVENTORY.md"
with open(path, "r", encoding="utf-8") as f:
    text = f.read()

r05_old = "| R05 | Profit & Loss | Financial | `/reports/profit-loss/` | `reports:profit_loss` | `views.profit_loss` | `reports/profit_loss.html` | Date range (`from`, `to`) | Print, Excel, PDF | Account breakdown links | Login required | **PASS** |"
r05_new = "| R05 | Profit & Loss | Financial | `/reports/profit-loss/` | `reports:profit_loss` | `views.profit_loss` | `reports/profit_loss.html` | Date range (`from`, `to`) | Print, Excel, PDF | Horizontal KPI cards, Table breakdown | Login required | **PASS** |"

assert r05_old in text, "r05_old not found"
text = text.replace(r05_old, r05_new)

with open(path, "w", encoding="utf-8") as f:
    f.write(text)
print("Updated R05 in docs/BILLENTRA_COMPLETE_REPORTS_INVENTORY.md!")

