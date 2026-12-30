import os

verify_script_path = os.path.join(os.path.dirname(__file__), "..", "scripts", "verify_final_pos_acceptance.py")

with open(verify_script_path, "r", encoding="utf-8") as f:
    text = f.read()

target = "from commerce.models import Product, Warehouse, WarehouseInventory, Invoice, Order, Party"
replacement = "from commerce.models import Product, Warehouse, Invoice, Order, Party\nfrom products.models import WarehouseInventory"

assert target in text, "Import line not found in verify script"
text = text.replace(target, replacement, 1)

with open(verify_script_path, "w", encoding="utf-8") as f:
    f.write(text)

print("Fixed WarehouseInventory import in verify_final_pos_acceptance.py")

