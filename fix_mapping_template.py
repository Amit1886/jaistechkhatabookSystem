from pathlib import Path
from datetime import datetime
import shutil

path = Path("templates/core_settings/team_support_mapping.html")
if not path.is_file():
    raise SystemExit(f"STOP: Template not found: {path}")

text = path.read_text(encoding="utf-8")
bad = 'id="platform_company"name="platform_company"'
good = 'id="platform_company" name="platform_company"'

count = text.count(bad)

if count == 0:
    print("Exact typo not found. No changes made.")
    for line_no, line in enumerate(text.splitlines(), 1):
        if "platform_company" in line:
            print(f"{line_no}: {line.strip()}")
elif count != 1:
    raise SystemExit(f"STOP: Found {count} occurrences. No changes made.")
else:
    backup = path.with_name(
        path.name + ".bak_" + datetime.now().strftime("%Y%m%d_%H%M%S")
    )
    shutil.copy2(path, backup)
    path.write_text(text.replace(bad, good, 1), encoding="utf-8")
    print("Template typo fixed.")
    print("Backup:", backup)
