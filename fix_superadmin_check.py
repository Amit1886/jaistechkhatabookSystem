from pathlib import Path
from datetime import datetime
import shutil

path = Path("create_initial_platform_identity.py")
text = path.read_text(encoding="utf-8-sig")

old = 'username="admin@example.com"'
new = 'username="admin"'

count = text.count(old)
if count != 1:
    raise SystemExit(
        f"STOP: Expected exactly one Superadmin username check; found {count}. No changes made."
    )

backup = path.with_name(
    path.name + ".bak_" + datetime.now().strftime("%Y%m%d_%H%M%S")
)
shutil.copy2(path, backup)
path.write_text(text.replace(old, new, 1), encoding="utf-8")

print("Superadmin username check corrected.")
print("Backup:", backup)
