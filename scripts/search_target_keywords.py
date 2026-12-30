with open("target_erp_routes.txt", "r", encoding="utf-8") as f:
    lines = f.readlines()

for kw in ["automation/bank-import", "wallet", "delivery", "distribution", "stock", "warehouse", "voucher", "quotation"]:
    matches = [l.strip() for l in lines if kw in l.lower()]
    print(f"\nKeyword '{kw}': {len(matches)} matches")
    for m in matches[:6]:
        print("  ", m)
