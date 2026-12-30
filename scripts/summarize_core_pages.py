with open("core_erp_list_pages.txt", "r", encoding="utf-8") as f:
    lines = f.readlines()

for prefix in ["commerce/", "products/", "warehouse/", "ledger/", "reports/", "crm/", "accounts/", "bank_import/", "pos/", "delivery/", "wallet/", "billing/"]:
    matching = [l.strip() for l in lines if l.startswith(prefix) or f" | {prefix.replace('/', '')}:" in l]
    print(f"\n=== {prefix.upper()} ({len(matching)}) ===")
    for m in matching[:15]:
        print("  ", m)
