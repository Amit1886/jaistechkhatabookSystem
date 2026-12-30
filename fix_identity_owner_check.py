from pathlib import Path
from datetime import datetime
import shutil

path = Path("create_initial_platform_identity.py")
if not path.is_file():
    raise SystemExit("STOP: Creation script not found.")

text = path.read_text(encoding="utf-8-sig")
old = 'username="crm360demo@example.com"'
new = 'username="crm360demo"'

count = text.count(old)
if count != 1:
    raise SystemExit(
        f"STOP: Expected exactly one incorrect username check; found {count}. No changes made."
    )

backup = path.with_name(
    path.name + ".bak_" + datetime.now().strftime("%Y%m%d_%H%M%S")
)
shutil.copy2(path, backup)
path.write_text(text.replace(old, new, 1), encoding="utf-8")

print("Username check corrected.")
print("Backup:", backup)
