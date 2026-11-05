import os
import re

path = r".\_RECOVERY_FROM_VSCODE_2026-09-14\d84_SESSION_ANALYSIS.txt"

with open(path, "r", encoding="utf-8", errors="replace") as f:
    text = f.read()

targets = [
    "enterprise_control_center/apps.py",
    "enterprise_control_center/models.py",
    "enterprise_control_center/serializers.py",
    "crm/migrations/0003_aiactivity_customertag_deal_dealnote_and_more.py",
    "saas/rbac_urls.py",
    "saas/rbac_views.py",
    "super_admin/apps.py",
    "content_studio/templates/content_studio/base_editor.html",
    "docs/web_intelligence_parallel.md",
    "templates/rbac/",
    "templates/web_intelligence/",
]

out = r".\_RECOVERY_FROM_VSCODE_2026-09-14\MISSING_FILES_RECOVERY_CANDIDATES.txt"

lines = text.splitlines()

with open(out, "w", encoding="utf-8") as report:

    report.write("=== MISSING FILE RECOVERY CANDIDATES ===\n\n")

    for target in targets:

        report.write("\n" + "=" * 110 + "\n")
        report.write("TARGET: " + target + "\n")
        report.write("=" * 110 + "\n")

        found = False

        for i, line in enumerate(lines):

            if target.lower() in line.lower():

                found = True

                start = max(0, i - 8)
                end = min(len(lines), i + 80)

                report.write(
                    f"\n--- MATCH AROUND LINE {i+1} ---\n"
                )

                for n in range(start, end):
                    report.write(f"{n+1}: {lines[n]}\n")

        if not found:
            report.write("NO DIRECT MATCH FOUND\n")

print("Created:")
print(out)
print("SIZE:", os.path.getsize(out), "bytes")
