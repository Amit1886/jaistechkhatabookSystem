import json
import os

path = r".\_RECOVERY_FROM_VSCODE_2026-09-14\COPILOT_SESSIONS\d84_editing_state.json"

with open(path, "r", encoding="utf-8", errors="replace") as f:
    data = json.load(f)

out = r".\_RECOVERY_FROM_VSCODE_2026-09-14\D84_EDITING_STATE_PRETTY.txt"

with open(out, "w", encoding="utf-8") as f:
    json.dump(data, f, indent=2, ensure_ascii=False)

print("DONE")
print("Output:", out)
print("Size:", os.path.getsize(out))
