import re

modules = {
    "Commerce": ["commerce", "orders", "payments"],
    "Inventory": ["products", "warehouse", "procurement"],
    "Accounting & Ledger": ["ledger", "reports", "accounts"],
    "CRM & Parties": ["crm", "leads"],
    "Banking & Bank Import": ["bank_import"],
    "POS & Retail": ["pos", "selfcheckout", "retail_os"],
    "Delivery & Logistics": ["delivery", "distribution"],
    "Wallet": ["wallet"],
    "Billing & SaaS": ["billing", "saas", "subscription"],
}

with open("discovered_routes.txt", "r", encoding="utf-8") as f:
    lines = f.readlines()

print(f"Total lines: {len(lines)}")

# Let's find UI routes (exclude api/, static/, admin/, etc.)
ui_routes = []
for line in lines:
    parts = line.strip().split(" | ")
    if len(parts) >= 3:
        url, name, cb = parts[0], parts[1], parts[2]
        if not url.startswith("api/") and not url.startswith("admin/") and not url.startswith("__debug__/"):
            ui_routes.append((url, name, cb))

print(f"Total non-API, non-admin UI routes: {len(ui_routes)}")

# Filter key list, dashboard, report routes
targets = []
for url, name, cb in ui_routes:
    # Look for list, dashboard, report, history, center, summary
    if any(k in url for k in [
        "commerce/", "ledger/", "reports/", "crm/", "products/", "warehouse/", "inventory/",
        "orders/", "invoices/", "payments/", "quotation", "voucher", "bank", "expense", "stock",
        "pos/", "delivery/", "wallet/", "billing/"
    ]):
        targets.append((url, name, cb))

print(f"Target ERP functional routes: {len(targets)}")

with open("target_erp_routes.txt", "w", encoding="utf-8") as f:
    for url, name, cb in sorted(targets, key=lambda x: x[0]):
        f.write(f"{url} | {name} | {cb}\n")

print("Saved target routes to target_erp_routes.txt")
