import json
import os
import urllib.parse

state_path = r".\_RECOVERY_FROM_VSCODE_2026-09-14\COPILOT_SESSIONS\d84_editing_state.json"
contents_dir = r".\_RECOVERY_FROM_VSCODE_2026-09-14\COPILOT_SESSIONS\d84_editing_contents"

TARGETS = [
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
    "docs/web_intelligence_parallel.md",
    "enterprise_control_center/apps.py",
    "enterprise_control_center/models.py",
    "enterprise_control_center/serializers.py",
    "saas/rbac_urls.py",
    "saas/rbac_views.py",
    "super_admin/apps.py",
    "content_studio/templates/content_studio/base_editor.html",
    "crm/migrations/0003_aiactivity_customertag_deal_dealnote_and_more.py",
]

with open(state_path, "r", encoding="utf-8", errors="replace") as f:
    data = json.load(f)

initial = data.get("initialFileContents", [])

mapping = {}

for item in initial:
    if not isinstance(item, list) or len(item) < 2:
        continue

    uri = item[0]
    content_id = item[1]

    if not isinstance(uri, str):
        continue

    # Remove VS Code query string
    uri_clean = uri.split("?", 1)[0]

    decoded = urllib.parse.unquote(uri_clean)

    # Normalize
    decoded = decoded.replace("\\", "/").lower()

    for target in TARGETS:
        if decoded.endswith("/" + target.lower()):
            mapping[target] = content_id

print("=" * 80)
print("D84 INITIAL FILE CONTENT MAPPING")
print("=" * 80)

for target in TARGETS:
    content_id = mapping.get(target)

    if content_id is None:
        print(f"[NOT FOUND] {target}")
        continue

    content_path = os.path.join(contents_dir, str(content_id))

    if os.path.isfile(content_path):
        size = os.path.getsize(content_path)
        print(f"[FOUND]     {target}")
        print(f"           ID   : {content_id}")
        print(f"           SIZE : {size} bytes")
    else:
        print(f"[MISSING CONTENT] {target}")
        print(f"           ID   : {content_id}")
        print(f"           EXPECTED: {content_path}")

print()
print("=" * 80)
print("SUMMARY")
print("=" * 80)
print("Targets :", len(TARGETS))
print("Mapped  :", len(mapping))
print("Content :", sum(
    1 for target, cid in mapping.items()
    if os.path.isfile(os.path.join(contents_dir, str(cid)))
))
