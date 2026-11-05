import os
import re

root = r".\_RECOVERY_FROM_VSCODE_2026-09-14\COPILOT_SESSIONS\d84_editing_contents"

targets = [
    "EnterpriseControlCenterConfig",
    "SuperAdminConfig",
    "RBAC",
    "web_intelligence",
    "ParallelClient",
    "WebIntelligenceConfig",
    "SearchAPIView",
    "ExtractAPIView",
    "dashboard.html",
]

print("=" * 90)
print("SEARCHING D84 EDITING CONTENTS FOR ACTUAL CODE")
print("=" * 90)

files = []

for dirpath, _, filenames in os.walk(root):
    for filename in filenames:
        path = os.path.join(dirpath, filename)
        files.append(path)

print("Content files:", len(files))
print()

for target in targets:
    print("-" * 90)
    print("TARGET:", target)

    found = False

    for path in files:
        try:
            with open(path, "r", encoding="utf-8", errors="replace") as f:
                text = f.read()
        except Exception:
            continue

        if target.lower() in text.lower():
            found = True

            print("FOUND IN:", os.path.basename(path))
            print("SIZE:", os.path.getsize(path), "bytes")

            lines = text.splitlines()

            for i, line in enumerate(lines):
                if target.lower() in line.lower():
                    start = max(0, i - 3)
                    end = min(len(lines), i + 4)

                    print("---- context ----")
                    for n in range(start, end):
                        print(f"{n+1}: {lines[n]}")

            print()

    if not found:
        print("NOT FOUND")

print()
print("=" * 90)
print("DONE")
print("=" * 90)
