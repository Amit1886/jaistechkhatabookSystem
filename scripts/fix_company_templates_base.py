import os

company_dir = "templates/company"
for filename in os.listdir(company_dir):
    filepath = os.path.join(company_dir, filename)
    with open(filepath, "r", encoding="utf-8") as f:
        content = f.read()
    if 'extends "base_ui.html"' in content:
        content = content.replace('extends "base_ui.html"', 'extends "base.html"')
        with open(filepath, "w", encoding="utf-8") as f:
            f.write(content)
        print(f"Replaced in {filename}")
print("Finished template base replacement.")

