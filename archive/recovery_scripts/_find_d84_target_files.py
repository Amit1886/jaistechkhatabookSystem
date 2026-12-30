import re
import os

root = os.path.expandvars(
    r"%APPDATA%\Code\User\workspaceStorage\b51221b4635f924e6723fef82ec7e8f6"
)

targets = [
    "enterprise_control_center",
    "crm",
    "content_studio",
    "saas",
    "super_admin",
    "web_intelligence",
    "media_library",
    "video_studio",
    "templates/rbac",
    "templates/web_intelligence",
    "sidebar.css",
    "sidebar.js",
    "base_ui.html",
    "sidebar.html",
    "rbac_views.py",
    "rbac_urls.py",
    "0003_aiactivity",
]

out = os.path.join(
    os.getcwd(),
    "_RECOVERY_FROM_VSCODE_2026-09-14",
    "d84_TARGET_FILE_REFERENCES.txt"
)

files_to_scan = []

for dirpath, dirnames, filenames in os.walk(root):
    for filename in filenames:
        full = os.path.join(dirpath, filename)

        if (
            "d84f3346-cef9-47fc-a212-05f22012c993" in full
            or filename in ["state.json"]
        ):
            files_to_scan.append(full)

with open(out, "w", encoding="utf-8") as report:
    for path in files_to_scan:
        try:
            with open(path, "r", encoding="utf-8", errors="replace") as f:
                text = f.read()
        except:
            continue

        lower = text.lower()

        matched = [x for x in targets if x.lower() in lower]

        if matched:
            report.write("\n" + "=" * 100 + "\n")
            report.write("SOURCE: " + path + "\n")
            report.write("MATCHES: " + ", ".join(matched) + "\n")
            report.write("=" * 100 + "\n")

            for line_no, line in enumerate(text.splitlines(), 1):
                if any(x.lower() in line.lower() for x in targets):
                    report.write(f"{line_no}: {line}\n")

print("Created:")
print(out)
print("SIZE:", os.path.getsize(out), "bytes")
