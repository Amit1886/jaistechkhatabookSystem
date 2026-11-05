import os
import re

root = r".\_RECOVERY_FROM_VSCODE_2026-09-14\COPILOT_SESSIONS"
out = r".\_RECOVERY_FROM_VSCODE_2026-09-14\WEB_INTELLIGENCE_RECOVERY.txt"

targets = [
    "web_intelligence/apps.py",
    "web_intelligence/services/parallel.py",
    "web_intelligence/services/security.py",
    "web_intelligence/services/normalize.py",
    "web_intelligence/serializers.py",
    "web_intelligence/views.py",
    "web_intelligence/urls.py",
    "web_intelligence/web_urls.py",
    "web_intelligence/tests.py",
    "templates/web_intelligence/dashboard.html",
    "docs/web_intelligence_parallel.md",
]

found = {}

for dirpath, _, filenames in os.walk(root):
    for filename in filenames:
        path = os.path.join(dirpath, filename)

        try:
            with open(path, "r", encoding="utf-8", errors="replace") as f:
                text = f.read()
        except Exception:
            continue

        for target in targets:
            if target.lower() in text.lower():
                found.setdefault(target, []).append((path, text))

with open(out, "w", encoding="utf-8") as f:
    f.write("=== WEB INTELLIGENCE RECOVERY REPORT ===\n\n")

    for target in targets:
        f.write("\n" + "=" * 100 + "\n")
        f.write("TARGET: " + target + "\n")
        f.write("=" * 100 + "\n")

        matches = found.get(target, [])

        if not matches:
            f.write("NO MATCH\n")
            continue

        f.write("MATCHES: " + str(len(matches)) + "\n")

        for path, text in matches:
            f.write("\n--- SOURCE: " + path + " ---\n")
            f.write(text)
            f.write("\n--- END SOURCE ---\n")

print("DONE")
print("Report:", out)
print("Size:", os.path.getsize(out), "bytes")
print("Targets found:")

for target in targets:
    print(target, "=>", len(found.get(target, [])))
