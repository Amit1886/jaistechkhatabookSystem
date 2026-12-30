import os

script_path = os.path.join(os.path.dirname(__file__), "..", "scripts", "verify_final_pos_acceptance.py")

with open(script_path, "r", encoding="utf-8") as f:
    text = f.read()

text = text.replace("from commerce.views import sales_voucher_quick_create_view", "from commerce.views import sales_voucher_quick_create as sales_voucher_quick_create_view")

with open(script_path, "w", encoding="utf-8") as f:
    f.write(text)

print("Updated sales_voucher_quick_create import alias!")

