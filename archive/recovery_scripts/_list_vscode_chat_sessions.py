import sqlite3
import json
from datetime import datetime

db = r".\_RECOVERY_FROM_VSCODE_2026-09-14\workspace_b51221\state.vscdb"

conn = sqlite3.connect("file:" + db + "?mode=ro", uri=True)

row = conn.execute(
    "SELECT value FROM ItemTable WHERE key = ?",
    ("chat.ChatSessionStore.index",)
).fetchone()

if not row:
    print("chat.ChatSessionStore.index NOT FOUND")
    conn.close()
    raise SystemExit

data = json.loads(row[0])

entries = data.get("entries", {})

print("\n=== CHAT SESSION INDEX ===")
print("Total sessions:", len(entries))
print()

for session_id, item in entries.items():

    title = item.get("title", "")
    last_ms = item.get("lastMessageDate")
    created_ms = item.get("timing", {}).get("created")

    def fmt(ms):
        if not ms:
            return "-"
        try:
            return datetime.fromtimestamp(ms / 1000).strftime("%Y-%m-%d %H:%M:%S")
        except Exception:
            return str(ms)

    print(
        f"{fmt(last_ms)} | "
        f"created={fmt(created_ms)} | "
        f"{session_id} | "
        f"{title}"
    )

conn.close()
