import sqlite3

db = r".\_RECOVERY_FROM_VSCODE_2026-09-14\workspace_b51221\state.vscdb"

conn = sqlite3.connect("file:" + db + "?mode=ro", uri=True)

query = """
SELECT key
FROM ItemTable
WHERE lower(key) LIKE '%chat%'
   OR lower(key) LIKE '%copilot%'
   OR lower(key) LIKE '%edit%'
   OR lower(key) LIKE '%session%'
   OR lower(key) LIKE '%editing%'
ORDER BY key
"""

rows = conn.execute(query).fetchall()

print("\n=== RELEVANT KEYS ===")
print("Total:", len(rows))
print()

for row in rows:
    print(row[0])

conn.close()
