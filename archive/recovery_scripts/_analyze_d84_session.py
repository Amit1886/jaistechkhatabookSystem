import json
import os

base = os.path.expandvars(
    r"%APPDATA%\Code\User\workspaceStorage\b51221b4635f924e6723fef82ec7e8f6"
)

session = "d84f3346-cef9-47fc-a212-05f22012c993"

paths = [
    os.path.join(base, "chatSessions", session + ".jsonl"),
    os.path.join(base, "GitHub.copilot-chat", "transcripts", session + ".jsonl"),
    os.path.join(base, "chatEditingSessions", session, "state.json"),
]

out = os.path.join(
    os.getcwd(),
    "_RECOVERY_FROM_VSCODE_2026-09-14",
    "d84_SESSION_ANALYSIS.txt"
)

with open(out, "w", encoding="utf-8") as report:
    report.write("=== D84 SESSION ANALYSIS ===\n\n")

    for path in paths:
        report.write("\n" + "=" * 100 + "\n")
        report.write("FILE: " + path + "\n")
        report.write("=" * 100 + "\n")

        if not os.path.exists(path):
            report.write("NOT FOUND\n")
            continue

        try:
            with open(path, "r", encoding="utf-8", errors="replace") as f:
                text = f.read()

            report.write(text)
            report.write("\n")
        except Exception as e:
            report.write("ERROR: " + repr(e) + "\n")

    contents_dir = os.path.join(
        base, "chatEditingSessions", session, "contents"
    )

    report.write("\n\n" + "=" * 100 + "\n")
    report.write("EDITING SESSION CONTENT FILES\n")
    report.write("=" * 100 + "\n")

    if os.path.isdir(contents_dir):
        for name in sorted(os.listdir(contents_dir)):
            path = os.path.join(contents_dir, name)

            if not os.path.isfile(path):
                continue

            try:
                size = os.path.getsize(path)
                report.write(f"\n--- CONTENT {name} ({size} bytes) ---\n")

                with open(path, "r", encoding="utf-8", errors="replace") as f:
                    report.write(f.read())

                report.write("\n")
            except Exception as e:
                report.write("ERROR: " + repr(e) + "\n")

print("Analysis created:")
print(out)
print()
print("SIZE:", os.path.getsize(out), "bytes")
