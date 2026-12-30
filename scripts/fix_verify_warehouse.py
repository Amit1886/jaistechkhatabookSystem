import os

path = os.path.join(os.path.dirname(__file__), "..", "scripts", "verify_final_pos_acceptance.py")
with open(path, "r", encoding="utf-8") as f:
    text = f.read()

target = 'wh, _ = Warehouse.objects.get_or_create(owner=owner, name="Main Audit Warehouse", defaults={"code": "WH-AUDIT"})'
replacement = 'wh, _ = Warehouse.objects.get_or_create(name="Main Audit Warehouse", defaults={"location": "Central Hub"})'

assert target in text, "Warehouse target not found"
text = text.replace(target, replacement, 1)

with open(path, "w", encoding="utf-8") as f:
    f.write(text)

print("Warehouse fixture updated successfully!")

