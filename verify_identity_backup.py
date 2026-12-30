import sqlite3
from pathlib import Path
from datetime import datetime
import os

# Use the confirmed local database path
source = Path(r"C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem\_appdata\Billentra\db.sqlite3")
if not source.is_file():
    raise SystemExit(f"STOP: Source database not found: {source}")

backup_dir = source.parent / "backups"
backup_dir.mkdir(parents=True, exist_ok=True)

backup = backup_dir / (
    "db_before_platform_identity_verified_"
    + datetime.now().strftime("%Y%m%d_%H%M%S")
    + ".sqlite3"
)

src = sqlite3.connect(str(source), timeout=30)
dst = sqlite3.connect(str(backup), timeout=30)
try:
    src.backup(dst)
    dst.commit()
    integrity = dst.execute("PRAGMA integrity_check").fetchone()[0]
    dst.close()
    dst = None

    size = backup.stat().st_size
    print("SOURCE:", source)
    print("BACKUP:", backup)
    print("BACKUP SIZE:", size, "bytes")
    print("INTEGRITY:", integrity)

    if integrity != "ok" or size <= 0:
        raise SystemExit("STOP: Backup verification failed.")
    print("VERIFIED: Backup is valid.")
finally:
    if dst is not None:
        dst.close()
    src.close()
