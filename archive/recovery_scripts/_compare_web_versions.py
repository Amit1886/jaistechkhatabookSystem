import os
import hashlib

root = r".\_RECOVERY_FROM_VSCODE_2026-09-14\COPILOT_SESSIONS"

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

for target in targets:
    print("\n" + "=" * 90)
    print(target)
    print("=" * 90)

    matches = []

    for dirpath, _, filenames in os.walk(root):
        for filename in filenames:
            path = os.path.join(dirpath, filename)

            try:
                with open(path, "r", encoding="utf-8", errors="replace") as f:
                    text = f.read()
            except:
                continue

            if target.lower() in text.lower():
                matches.append((path, text))

    for i, (path, text) in enumerate(matches, 1):
        sha = hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]

        print(f"VERSION {i}")
        print("SOURCE :", path)
        print("SIZE   :", len(text), "bytes")
        print("SHA256 :", sha)

        # First useful lines only
        lines = text.splitlines()

        print("FIRST LINES:")
        for line in lines[:8]:
            print("  " + line[:180])

