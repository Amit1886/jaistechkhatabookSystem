import os

script_path = os.path.join(os.path.dirname(__file__), "..", "scripts", "verify_final_pos_acceptance.py")

with open(script_path, "r", encoding="utf-8") as f:
    text = f.read()

target = """dummy_inv = Invoice.objects.filter(order__owner=owner).first()
if not dummy_inv:
    dummy_order = Order.objects.create(owner=owner)
    dummy_inv = Invoice.objects.create(order=dummy_order, amount=Decimal("150.00"), status="paid")"""

replacement = """dummy_party, _ = Party.objects.get_or_create(owner=owner, name="Walk-in Customer", defaults={"party_type": "customer"})
dummy_inv = Invoice.objects.filter(order__owner=owner).first()
if not dummy_inv:
    dummy_order = Order.objects.create(owner=owner, party=dummy_party)
    dummy_inv = Invoice.objects.create(order=dummy_order, amount=Decimal("150.00"), status="paid")"""

assert target in text, "target not found"
text = text.replace(target, replacement, 1)

with open(script_path, "w", encoding="utf-8") as f:
    f.write(text)

print("Added dummy_party to dummy_order successfully!")

