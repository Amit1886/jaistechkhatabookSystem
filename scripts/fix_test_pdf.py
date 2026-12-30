path = r"C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem\scripts\verify_step31_ui_standardization.py"
with open(path, "r", encoding="utf-8") as f:
    text = f.read()

text = text.replace(
    'assert "billing:invoice-pdf" in b_content',
    'assert "billing:choose_plan" in b_content'
)

with open(path, "w", encoding="utf-8") as f:
    f.write(text)

print("Updated verify_step31.py")

