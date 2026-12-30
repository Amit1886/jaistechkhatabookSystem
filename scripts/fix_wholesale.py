import os

script_path = os.path.join(os.path.dirname(__file__), "..", "scripts", "verify_final_pos_acceptance.py")

with open(script_path, "r", encoding="utf-8") as f:
    text = f.read()

target = """"b2b_price": Decimal("130.00"),"""
replacement = """"b2b_price": Decimal("130.00"),\n        "wholesale_price": Decimal("120.00"),"""

assert target in text, "target not found"
text = text.replace(target, replacement, 1)

with open(script_path, "w", encoding="utf-8") as f:
    f.write(text)

print("Added wholesale_price successfully!")

