import os
import re

path = r".\_RECOVERY_FROM_VSCODE_2026-09-14\d84_SESSION_ANALYSIS.txt"

targets = [
    r"enterprise_control_center",
    r"crm",
    r"content_studio",
    r"saas",
    r"super_admin",
    r"web_intelligence",
    r"rbac_views\.py",
    r"rbac_urls\.py",
    r"base_editor\.html",
    r"0003_aiactivity",
    r"generate_keyboard_inventory\.py",
    r"generate_navigation_profiles\.py",
    r"scripts\\jp\.py",
]

with open(path, "r", encoding="utf-8", errors="replace") as f:
    text = f.read()

lines = text.splitlines()

print("=" * 100)
print("D84 RECOVERY MATCHES")
print("=" * 100)

seen = set()

for i, line in enumerate(lines):
    if any(re.search(pattern, line, re.IGNORECASE) for pattern in targets):

        # Avoid printing the same surrounding block repeatedly
        block_start = max(0, i - 3)
        block_end = min(len(lines), i + 8)

        key = (block_start, block_end)

        if key in seen:
            continue

        seen.add(key)

        print()
        print(f"--- lines {block_start + 1} to {block_end} ---")

        for n in range(block_start, block_end):
            print(f"{n + 1}: {lines[n]}")

print()
print("=" * 100)
print("TOTAL MATCH BLOCKS:", len(seen))
