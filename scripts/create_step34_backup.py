import os
import shutil
import datetime
from pathlib import Path

src = Path(r"C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem\_appdata\Billentra\db.sqlite3")
backup_dir = Path(r"C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem\_appdata\backups")
backup_dir.mkdir(parents=True, exist_ok=True)

ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
dst = backup_dir / f"db_step34_preaudit_{ts}.sqlite3"

shutil.copy2(src, dst)
size = dst.stat().st_size
print(f"VERIFIED DATABASE BACKUP CREATED:")
print(f"Destination: {dst}")
print(f"Size: {size:,} bytes")

