import os

path = r"C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem\docs\BILLENTRA_COMPLETE_REPORTS_INVENTORY.md"
with open(path, "r", encoding="utf-8") as f:
    text = f.read()

r06_old = "| R06 | Party Ledger | Financial | `/reports/party-ledger/` | `reports:party_ledger` | `views.party_ledger` | `reports/party_ledger.html` | Party dropdown, Date range | None (Missing) | Static entries | Login required | **PASS** (UI) / **PARTIAL** (Gaps) |"
r06_new = "| R06 | Party Ledger | Financial | `/reports/party-ledger/` | `reports:party_ledger` | `views.party_ledger` | `reports/party_ledger.html` | Party, Date range, Type, Search `q` | Print, Excel, PDF | Party view, Txn view, Running balance | Login required | **PASS** |"

r07_old = "| R07 | Outstanding Report | Financial | `/reports/outstanding/` | `reports:outstanding` | `views.outstanding` | `reports/outstanding.html` | Date range (`from`, `to`) | None (Missing) | Static text (Party name unlinked) | Login required | **PASS** (UI) / **PARTIAL** (Gaps) |"
r07_new = "| R07 | Outstanding Report | Financial | `/reports/outstanding/` | `reports:outstanding` | `views.outstanding` | `reports/outstanding.html` | Party type, Balance status, Search `q` | Print, Excel, PDF | Party view, Party ledger link, Status badges | Login required | **PASS** |"

assert r06_old in text, "r06_old not found"
assert r07_old in text, "r07_old not found"

text = text.replace(r06_old, r06_new).replace(r07_old, r07_new)

with open(path, "w", encoding="utf-8") as f:
    f.write(text)
print("Updated R06 & R07 in BILLENTRA_COMPLETE_REPORTS_INVENTORY.md successfully!")

