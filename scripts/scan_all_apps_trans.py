import os
import re

APPS = ["templates", "core", "commerce", "khataapp", "billing", "accounts", "crm", "reports", "core_settings", "enterprise_control_center", "pos", "selfcheckout", "content_studio", "video_studio", "chatbot", "smart_bi", "ai_insights", "ai_ocr"]

def scan_trans(filepath):
    results = set()
    try:
        with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
            content = f.read()
    except Exception:
        return results

    # {% trans "..." %}
    matches = re.findall(r'{%\s*trans\s+[\'"](.*?)[\'"]\s*%}', content)
    for m in matches:
        if m.strip():
            results.add(m.strip())
    # {% blocktrans %}...{% endblocktrans %}
    bt = re.findall(r'{%\s*blocktrans(?:\s+.*?)?\s*%}(.*?){%\s*endblocktrans\s*%}', content, re.DOTALL)
    for b in bt:
        c = b.strip()
        if c and len(c) < 200:
            results.add(c)
    return results

all_strings = set()
for app in APPS:
    for root, dirs, files in os.walk(app):
        for f in files:
            if f.endswith(".html"):
                all_strings.update(scan_trans(os.path.join(root, f)))

print(f"Total unique trans strings across all app templates: {len(all_strings)}")
for s in sorted(list(all_strings))[:30]:
    print(f"- {s}")

