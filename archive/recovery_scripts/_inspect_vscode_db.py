import sqlite3

db = r".\_RECOVERY_FROM_VSCODE_2026-09-14\workspace_b51221\state.vscdb"

conn = sqlite3.connect("file:" + db + "?mode=ro", uri=True)

print("\n=== DATABASE TABLES ===\n")

tables = conn.execute(
    "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
).fetchall()

for row in tables:
    print(row[0])

conn.close()
