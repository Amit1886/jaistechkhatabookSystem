import os

script_path = os.path.join(os.path.dirname(__file__), "..", "scripts", "verify_final_pos_acceptance.py")

with open(script_path, "r", encoding="utf-8") as f:
    text = f.read()

target = """session_sc = CheckoutSession.objects.create(
    owner=owner,
    status=CheckoutSession.Status.ACTIVE,
    channel=CheckoutSession.Channel.IN_STORE,
)"""

replacement = """session_sc = CheckoutSession.objects.create(
    owner=owner,
    status=CheckoutSession.Status.ACTIVE,
)"""

assert target in text, "target not found"
text = text.replace(target, replacement, 1)

with open(script_path, "w", encoding="utf-8") as f:
    f.write(text)

print("Updated CheckoutSession creation in verify_final_pos_acceptance.py!")

