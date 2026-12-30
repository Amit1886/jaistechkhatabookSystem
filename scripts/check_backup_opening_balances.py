import sqlite3

backups = [
    "_appdata/backups/db_step72_1_prestart_20261115_180331.sqlite3",
    "_appdata/backups/db_step72_root_prestart_20261115_171003.sqlite3",
    "_appdata/backups/db_step70_prestart_20261115_162252.sqlite3",
]

for b in backups:
    try:
        conn = sqlite3.connect(b)
        cur = conn.cursor()
        cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='bank_import_bankaccountopeningbalance'")
        tbl = cur.fetchone()
        if tbl:
            cur.execute("SELECT count(*), * FROM bank_import_bankaccountopeningbalance")
            rows = cur.fetchall()
            print(f"Backup {b}: {rows}")
        else:
            print(f"Backup {b}: Table bank_import_bankaccountopeningbalance DOES NOT EXIST")
        conn.close()
    except Exception as e:
        print(f"Backup {b}: Error {e}")
