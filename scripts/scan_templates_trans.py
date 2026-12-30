import os
import re

TEMPLATES_DIR = "templates"
CORE_TEMPLATES = ["templates/core/base_ui.html", "templates/core/sidebar.html", "templates/core/_language_selector.html", "templates/core/pc_universal.html"]

def scan_trans_tags(filepath):
    results = set()
    if not os.path.exists(filepath):
        return results
    with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
        content = f.read()

    # Matches {% trans "..." %} or {% trans '...' %}
    matches = re.findall(r'{%\s*trans\s+[\'"](.*?)[\'"]\s*%}', content)
    for m in matches:
        results.add(m)
    # Matches {% blocktrans %}...{% endblocktrans %}
    bt_matches = re.findall(r'{%\s*blocktrans(?:\s+.*?)?\s*%}(.*?){%\s*endblocktrans\s*%}', content, re.DOTALL)
    for b in bt_matches:
        cleaned = b.strip()
        if cleaned:
            results.add(cleaned)
    return results

all_strings = set()
for root, dirs, files in os.walk(TEMPLATES_DIR):
    for f in files:
        if f.endswith(".html"):
            p = os.path.join(root, f)
            all_strings.update(scan_trans_tags(p))

print(f"Total unique trans strings in templates: {len(all_strings)}")
core_strings = set()
for p in CORE_TEMPLATES:
    core_strings.update(scan_trans_tags(p))
print(f"Total unique trans strings in core UI templates: {len(core_strings)}")
for s in sorted(core_strings):
    print(f"- {s}")

