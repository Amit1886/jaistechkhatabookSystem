from pathlib import Path

targets = [
    Path("core_settings/views.py"),
    Path("core_settings/urls.py"),
    Path("templates/core_settings/team_support_mapping.html"),
]

for path in targets:
    print(f"\n{'=' * 25} {path} {'=' * 25}")
    if not path.exists():
        print("FILE NOT FOUND")
        continue

    lines = path.read_text(encoding="utf-8-sig").splitlines()
    matches = [
        i for i, line in enumerate(lines)
        if "team_support_mapping" in line
        or "platform_tenants" in line
        or "platform_companies" in line
        or "platform_branches" in line
    ]

    if path.name == "team_support_mapping.html":
        matches = [
            i for i, line in enumerate(lines)
            if any(key in line for key in (
                "platform_tenant", "platform_company",
                "branch", "platform_tenants",
                "platform_companies", "platform_branches"
            ))
        ]

    shown = set()
    for i in matches:
        for j in range(max(0, i - 5), min(len(lines), i + 8)):
            if j not in shown:
                print(f"{j + 1}: {lines[j]}")
                shown.add(j)
        print("---")
