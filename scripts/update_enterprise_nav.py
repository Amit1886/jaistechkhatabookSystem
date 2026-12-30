import pathlib

p = pathlib.Path(r"C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem\core\templatetags\enterprise_navigation.py")
content = p.read_text(encoding="utf-8")

old_inv = '("Inventory", "bi-box-seam", (("Products", "commerce:product_list", "commerce.inventory", "bi-box", False), ("Categories", "commerce:add_category", "commerce.inventory", "bi-tags", False), ("Warehouses", "commerce:warehouse_list", "commerce.inventory", "bi-building", False), ("Stock Transfer", "ledger:stock_transfer_list", "inventory.stock_transfer", "bi-arrow-left-right", False), ("Low Stock", "reports:low_stock", "reports.advanced", "bi-exclamation-triangle", False))),'

new_inv = '("Inventory", "bi-box-seam", (("Item", "commerce:product_list", "commerce.inventory", "bi-box", False), ("Item Group", "commerce:add_category", "commerce.inventory", "bi-tags", False), ("Material Centre", "commerce:warehouse_list", "commerce.inventory", "bi-building", False), ("Material Centre Group", "commerce:warehouse_group_list", "commerce.inventory", "bi-diagram-3", False), ("Unit", "commerce:unit_list", "commerce.inventory", "bi-rulers", False), ("Unit Conversion", "commerce:unit_conversion_list", "commerce.inventory", "bi-arrow-left-right", False), ("Stock Transfer", "ledger:stock_transfer_list", "inventory.stock_transfer", "bi-arrow-repeat", False), ("Low Stock", "reports:low_stock", "reports.advanced", "bi-exclamation-triangle", False))),'

if old_inv in content:
    content = content.replace(old_inv, new_inv)
    p.write_text(content, encoding="utf-8")
    print("Updated enterprise_navigation.py with all 6 Inventory Masters")
else:
    print("Could not find old_inv in enterprise_navigation.py")

