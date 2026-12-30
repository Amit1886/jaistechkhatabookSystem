import sqlite3

db = r".\_RECOVERY_FROM_VSCODE_2026-09-14\workspace_b51221\state.vscdb"

conn = sqlite3.connect("file:" + db + "?mode=ro", uri=True)

keys = [
    "GitHub.copilot-chat",
    "chat.ChatSessionStore.index",
    "agentSessions.model.cache",
    "agentSessions.readDateBaseline2",
    "agentSessions.state.cache",
    "chat.customModes.copilotcli",
    "chat.customModes.local",
    "terminalChat.toolSessionMappings",
]

print("\n=== KEY DETAILS ===\n")

for key in keys:
    row = conn.execute(
        "SELECT key, typeof(value), length(value), substr(value,1,1000) "
        "FROM ItemTable WHERE key = ?",
        (key,)
    ).fetchone()

    if row:
        print("=" * 80)
        print("KEY:", row[0])
        print("TYPE:", row[1])
        print("LENGTH:", row[2])
        print("PREVIEW:")
        print(row[3])
        print()

conn.close()
