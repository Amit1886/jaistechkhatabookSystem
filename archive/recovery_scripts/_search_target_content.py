import os
import re

root = r".\_RECOVERY_FROM_VSCODE_2026-09-14\COPILOT_SESSIONS"

targets = [
    "EnterpriseControlCenterConfig",
    "class EnterpriseControlCenter",
    "class UserProfile",
    "saas.rbac_urls",
    "RBAC",
    "SuperAdminConfig",
    "base_editor.html",
    "DealNote",
    "AIAActivity",
    "CustomerTag",
]

out = r".\_RECOVERY_FROM_VSCODE_2026-09-14\TARGET_CONTENT_SEARCH.txt"

files = []

for dirpath, dirnames, filenames in os.walk(root):
    for name in filenames:
        path = os.path.join(dirpath, name)
        try:
            with open(path, "r", encoding="utf-8", errors="replace") as f:
                text = f.read()
        except:
            continue

        for target in targets:
            if target.lower() in text.lower():
                files.append((path, target, text))

with open(out, "w", encoding="utf-8") as report:
    report.write("=== TARGET CONTENT SEARCH ===\n\n")

    for path, target, text in files:
        report.write("\n" + "=" * 120 + "\n")
        report.write("FILE: " + path + "\n")
        report.write("MATCH: " + target + "\n")
        report.write("=" * 120 + "\n")

        lines = text.splitlines()

        for i, line in enumerate(lines):
            if target.lower() in line.lower():
                start = max(0, i - 15)
                end = min(len(lines), i + 60)

                report.write(f"\n--- MATCH LINE {i+1} ---\n")

                for n in range(start, end):
                    report.write(f"{n+1}: {lines[n]}\n")

print("DONE")
print("Found matches:", len(files))
print("Report:", out)
print("Size:", os.path.getsize(out), "bytes")
