with open("target_erp_routes.txt", "r", encoding="utf-8") as f:
    lines = [l.strip() for l in f.readlines()]

print("=== COMMERCE ===")
for l in lines:
    if l.startswith("commerce/") and any(k in l for k in ["order", "invoice", "payment", "quotation", "voucher", "product", "warehouse", "unit", "category", "stock"]):
        print(l)

print("\n=== LEDGER ===")
for l in lines:
    if l.startswith("ledger/"):
        print(l)

print("\n=== ACCOUNTS ===")
for l in lines:
    if l.startswith("accounts/") and any(k in l for k in ["expense", "ledger"]):
        print(l)

print("\n=== CRM ===")
for l in lines:
    if l.startswith("crm/") and not l.startswith("crm/api/"):
        print(l)

print("\n=== REPORTS ===")
for l in lines:
    if l.startswith("reports/") and any(k in l for k in ["profit", "balance", "trial", "day-book", "bank-book", "cash-book", "roj-namcha", "financial"]):
        print(l)

print("\n=== POS & SELFCHECKOUT ===")
for l in lines:
    if (l.startswith("pos/") or l.startswith("selfcheckout/")) and not "^" in l:
        print(l)

print("\n=== BANK IMPORT ===")
for l in lines:
    if l.startswith("automation/bank-import/"):
        print(l)
