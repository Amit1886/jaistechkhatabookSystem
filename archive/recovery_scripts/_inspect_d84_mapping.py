import json
import os
import re

state_path = r".\_RECOVERY_FROM_VSCODE_2026-09-14\COPILOT_SESSIONS\d84_editing_state.json"
contents_dir = r".\_RECOVERY_FROM_VSCODE_2026-09-14\COPILOT_SESSIONS\d84_editing_contents"

with open(state_path, "r", encoding="utf-8", errors="replace") as f:
    text = f.read()

print("=" * 100)
print("D84 EDITING STATE STRUCTURE")
print("=" * 100)

# Print every occurrence of our target paths with surrounding JSON text.
targets = [
    "web_intelligence/apps.py",
    "web_intelligence/serializers.py",
    "web_intelligence/services/normalize.py",
    "web_intelligence/services/parallel.py",
    "web_intelligence/services/security.py",
    "web_intelligence/tests.py",
    "web_intelligence/urls.py",
    "web_intelligence/views.py",
    "web_intelligence/web_urls.py",
    "templates/web_intelligence/dashboard.html",
    "enterprise_control_center/apps.py",
    "enterprise_control_center/models.py",
    "enterprise_control_center/serializers.py",
    "saas/rbac_urls.py",
    "saas/rbac_views.py",
    "super_admin/apps.py",
    "content_studio/templates/content_studio/base_editor.html",
    "crm/migrations/0003_aiactivity_customertag_deal_dealnote_and_more.py",
]

for target in targets:
    print()
    print("#" * 100)
    print("TARGET:", target)

    positions = [m.start() for m in re.finditer(re.escape(target), text, re.IGNORECASE)]

    if not positions:
        print("NO OCCURRENCE")
        continue

    print("Occurrences:", len(positions))

    for pos in positions[:10]:
        start = max(0, pos - 500)
        end = min(len(text), pos + 1000)

        snippet = text[start:end]

        print("-" * 100)
        print(snippet)

print()
print("=" * 100)
print("CONTENT FILE INVENTORY")
print("=" * 100)

for filename in sorted(os.listdir(contents_dir)):
    path = os.path.join(contents_dir, filename)

    if os.path.isfile(path):
        size = os.path.getsize(path)

        with open(path, "rb") as f:
            raw = f.read(500)

        preview = raw.decode("utf-8", errors="replace")
        preview = preview.replace("\r", "\\r").replace("\n", "\\n")

        print(f"{filename:12} {size:8} bytes | {preview[:180]}")
