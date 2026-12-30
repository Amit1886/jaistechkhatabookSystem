import re

with open("target_erp_routes.txt", "r", encoding="utf-8") as f:
    lines = f.readlines()

list_or_dash = []
for line in lines:
    url, name, cb = line.strip().split(" | ")
    # Filter for list, dashboard, report or overview pages
    if any(term in url.lower() or term in name.lower() for term in [
        "list", "dashboard", "summary", "report", "history", "catalog", "manage", "orders", "invoices", "payments", "vouchers", "products", "warehouses", "customers", "leads", "expenses", "quotations", "stock"
    ]):
        if not re.search(r'<[^>]+>', url): # exclude detail/edit parameterized routes for primary list inventory
            list_or_dash.append((url, name, cb))

print(f"Total primary list/dashboard/report pages (unparameterized): {len(list_or_dash)}")

with open("core_erp_list_pages.txt", "w", encoding="utf-8") as f:
    for url, name, cb in sorted(list(set(list_or_dash)), key=lambda x: x[0]):
        f.write(f"{url} | {name} | {cb}\n")

print("Saved to core_erp_list_pages.txt")
