import json
import re

path = r".\_RECOVERY_FROM_VSCODE_2026-09-14\COPILOT_SESSIONS\d84_editing_state.json"

with open(path, "r", encoding="utf-8", errors="replace") as f:
    data = json.load(f)

text = json.dumps(data, ensure_ascii=False)

patterns = [
    r'file:///[^"]+',
    r'/c%3A/Users/hp/Pictures/gethub%20project/jaistechkhatabookSystem/[^"]+',
]

found = set()

for pattern in patterns:
    for match in re.findall(pattern, text):
        decoded = match.replace("%3A", ":").replace("%20", " ")
        if any(x in decoded.lower() for x in [
            "web_intelligence",
            "enterprise_control_center",
            "saas",
            "rbac",
            "super_admin",
            "crm",
            "content_studio",
            "templates"
        ]):
            found.add(decoded)

print("=== D84 TARGET FILES ===")

for item in sorted(found):
    print(item)

print("\nTOTAL:", len(found))
