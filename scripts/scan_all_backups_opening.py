import glob, sqlite3

for path in sorted(glob.glob("_appdata/backups/*.sqlite3")):
    try:
        conn = sqlite3.connect(path)
        cur = conn.cursor()
        cur.execute("SELECT count(*) FROM sqlite_master WHERE type='table' AND name='bank_import_bankaccountopeningbalance'")
        if cur.fetchone()[0]:
            cur.execute("SELECT count(*), status, document_reference, opening_balance FROM bank_import_bankaccountopeningbalance")
            row = cur.fetchone()
            print(f"{path}: count={row[0]}, status={row[1]}, ref={row[2]}, amount={row[3]}")
        else:
            print(f"{path}: NO_TABLE")
        conn.close()
    except Exception as e:
        print(f"{path}: ERR {e}")
