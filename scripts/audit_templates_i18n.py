import os
import sys
from pathlib import Path

BASE_DIR = Path(r"C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem")
IGNORE_DIRS = {".git", ".venv", "build", "node_modules", ".gradle", "dist", "tmp", "temp"}

total_templates = 0
template_files = []

for root, dirs, files in os.walk(BASE_DIR):
    # filter out ignored directories
    dirs[:] = [d for d in dirs if d not in IGNORE_DIRS and "flutter_offline_billing_app" not in os.path.join(root, d)]
    if os.path.basename(root) == "templates" or "templates" in Path(root).parts:
        for f in files:
            if f.endswith(".html"):
                p = os.path.join(root, f)
                total_templates += 1
                template_files.append(p)

print(f"Total production Django templates: {total_templates}")

# Check trans tag usage
with_trans = 0
without_trans = 0
for tf in template_files:
    try:
        with open(tf, "r", encoding="utf-8", errors="ignore") as f:
            content = f.read()
            if "{% trans " in content or "{% blocktrans" in content or "{% translate " in content or "{% blocktranslate" in content:
                with_trans += 1
            else:
                without_trans += 1
    except Exception:
        pass

print(f"Templates using i18n tags: {with_trans}")
print(f"Templates without i18n tags: {without_trans}")

