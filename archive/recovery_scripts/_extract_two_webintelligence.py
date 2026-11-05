import json, os

state = r".\_RECOVERY_FROM_VSCODE_2026-09-14\COPILOT_SESSIONS\d84_editing_state.json"

with open(state, "r", encoding="utf-8", errors="replace") as f:
    data = json.load(f)

def walk(x):
    if isinstance(x, dict):
        yield x
        for v in x.values():
            yield from walk(v)
    elif isinstance(x, list):
        for v in x:
            yield from walk(v)

targets = [
    "web_intelligence/services/security.py",
    "web_intelligence/web_urls.py"
]

for target in targets:
    print("\n" + "="*70)
    print(target)
    print("="*70)

    found = False

    for obj in walk(data):
        uri = obj.get("uri")
        if isinstance(uri, dict):
            path = str(uri.get("fsPath", ""))
            if target.replace("/", "\\") in path:
                edits = obj.get("edits", [])
                for edit in edits:
                    text = edit.get("text")
                    if text:
                        print(text[:5000])
                        found = True

    if not found:
        print("NOT FOUND")
