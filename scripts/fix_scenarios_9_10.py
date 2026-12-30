import os

script_path = os.path.join(os.path.dirname(__file__), "..", "scripts", "verify_final_pos_acceptance.py")

with open(script_path, "r", encoding="utf-8") as f:
    text = f.read()

# Fix Scenario 9: pass dummy invoice
target_sc9 = """print_dispatch = dispatch_receipt_print(invoice_id=None, terminal=None, printer_type="escpos_usb")
record(9, "POS ESC/POS Hardware Fallback Handling", print_dispatch.get("hardware_direct_escpos_available") is False, "Browser HTML5 print fallback armed")"""

replacement_sc9 = """# 9. POS Terminal Hardware Fallback Service (honest reporting when hardware absent)
dummy_inv = Invoice.objects.filter(order__owner=owner).first()
if not dummy_inv:
    dummy_order = Order.objects.create(owner=owner)
    dummy_inv = Invoice.objects.create(order=dummy_order, amount=Decimal("150.00"), status="paid")
print_dispatch = dispatch_receipt_print(invoice_id=dummy_inv.id, terminal=None, printer_type="escpos_usb")
record(9, "POS ESC/POS Hardware Fallback Handling", print_dispatch.get("ok") is True and print_dispatch.get("hardware_direct_escpos_available") is False and print_dispatch.get("fallback_triggered") is True, "Browser HTML5 print fallback armed")"""

assert target_sc9 in text, "target_sc9 not found"
text = text.replace(target_sc9, replacement_sc9, 1)

# Fix Scenario 10: import products.models.Product instead of apps.platform.products
target_sc10 = """from pos.views import _commerce_product_for
from apps.platform.products.models import Product as PlatformProduct
plat_p, _ = PlatformProduct.objects.get_or_create(sku="PLAT-POS-01", defaults={"name": "Platform Soda", "b2c_price": Decimal("40.00")})
comm_p = _commerce_product_for(plat_p, owner)
record(10, "Platform Product to Commerce Product Mapping", comm_p.sku == "PLAT-POS-01", f"Mapped SKU: {comm_p.sku}")"""

replacement_sc10 = """from pos.views import _commerce_product_for
from products.models import Product as PlatformProductModel
plat_p, _ = PlatformProductModel.objects.get_or_create(sku="PLAT-POS-01", defaults={"name": "Platform Soda", "b2c_price": Decimal("40.00"), "mrp": Decimal("40.00"), "b2b_price": Decimal("35.00"), "wholesale_price": Decimal("30.00"), "barcode": "PLAT-BAR-01"})
comm_p = _commerce_product_for(plat_p, owner)
record(10, "Platform Product to Commerce Product Mapping", comm_p.sku == "PLAT-POS-01", f"Mapped SKU: {comm_p.sku}")"""

assert target_sc10 in text, "target_sc10 not found"
text = text.replace(target_sc10, replacement_sc10, 1)

with open(script_path, "w", encoding="utf-8") as f:
    f.write(text)

print("Updated scenarios 9 & 10 in verify_final_pos_acceptance.py successfully!")

