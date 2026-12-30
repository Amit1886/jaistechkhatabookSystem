import os

script_path = os.path.join(os.path.dirname(__file__), "..", "scripts", "verify_final_pos_acceptance.py")

with open(script_path, "r", encoding="utf-8") as f:
    text = f.read()

target = """# 27. Self-Checkout Session Creation
session_sc = CheckoutSession.objects.create(
    owner=owner,
    status=CheckoutSession.Status.ACTIVE,
)
CheckoutCartItem.objects.create(session=session_sc, product=p1, quantity=1, unit_price=p1.price)
record(27, "Self-Checkout In-Store Session Creation", session_sc.items.count() == 1, f"Session Key: {session_sc.session_key}")"""

replacement = """# 27. Self-Checkout Session Creation
from selfcheckout.services import add_scan
session_sc = CheckoutSession.objects.create(
    owner=owner,
    status=CheckoutSession.Status.ACTIVE,
)
cart_item = add_scan(session=session_sc, product_id=p1.id, quantity=1)
session_sc.refresh_from_db()
record(27, "Self-Checkout In-Store Session Creation", session_sc.items.count() == 1 and session_sc.total > 0, f"Session Key: {session_sc.session_key}, Total: {session_sc.total}")"""

assert target in text, "target not found"
text = text.replace(target, replacement, 1)

with open(script_path, "w", encoding="utf-8") as f:
    f.write(text)

print("Updated Self-Checkout test using add_scan!")

