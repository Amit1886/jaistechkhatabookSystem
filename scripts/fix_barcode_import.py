import os

script_path = os.path.join(os.path.dirname(__file__), "..", "scripts", "verify_final_pos_acceptance.py")

with open(script_path, "r", encoding="utf-8") as f:
    text = f.read()

text = text.replace("from commerce.views import voucher_barcode_lookup_api", "from commerce.views import barcode_lookup_api as voucher_barcode_lookup_api")

with open(script_path, "w", encoding="utf-8") as f:
    f.write(text)

print("Updated barcode_lookup_api alias import!")

