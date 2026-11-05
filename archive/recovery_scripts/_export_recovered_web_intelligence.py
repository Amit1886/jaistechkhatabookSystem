import os

root = r".\_RECOVERY_FROM_VSCODE_2026-09-14\COPILOT_SESSIONS\d84_editing_contents"
out = r".\_RECOVERY_FROM_VSCODE_2026-09-14\RECOVERED_WEB_INTELLIGENCE"

os.makedirs(out, exist_ok=True)

mapping = {
    "d7a6920": "web_intelligence/apps.py",
    "0f0afa1": "web_intelligence/tests.py",
    "2182095": "web_intelligence/services/normalize.py",
    "0535ee4": "web_intelligence/services/parallel.py",
    "4376cdd": "web_intelligence/services/security.py",
    "ecca59d": "web_intelligence/urls.py",
    "eec8e6e": "web_intelligence/views.py",
    "c027526": "web_intelligence/web_urls.py",
    "8d6a57f": "web_intelligence/serializers.py",
    "dc9bed4": "docs/web_intelligence_parallel.md",
}

# Find dashboard separately because its exact content ID needs verification.
possible_dashboard = [
    "25ad13f",
    "52e1c19",
    "94c2147",
    "b39da3c",
    "c14db26",
]

for content_id, target in mapping.items():
    src = os.path.join(root, content_id)

    if not os.path.isfile(src):
        print("[MISSING]", content_id, "->", target)
        continue

    dst = os.path.join(out, target)
    os.makedirs(os.path.dirname(dst), exist_ok=True)

    with open(src, "rb") as f:
        data = f.read()

    with open(dst, "wb") as f:
        f.write(data)

    print("[RECOVERED]", target, "=", len(data), "bytes")

print()
print("=" * 80)
print("RECOVERED FILES")
print("=" * 80)

for dirpath, _, filenames in os.walk(out):
    for filename in filenames:
        path = os.path.join(dirpath, filename)
        print(os.path.relpath(path, out), os.path.getsize(path), "bytes")

print()
print("Recovery folder:")
print(out)
