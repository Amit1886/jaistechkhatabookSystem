import os
import re

def parse_po(file_path):
    entries = {}
    if not os.path.exists(file_path):
        return entries
    with open(file_path, "r", encoding="utf-8") as f:
        content = f.read()

    blocks = content.split("\n\n")
    for block in blocks:
        lines = block.strip().split("\n")
        msgid = None
        msgstr = None
        for line in lines:
            if line.startswith("msgid "):
                m = re.match(r'msgid "(.*)"', line)
                if m:
                    msgid = m.group(1)
            elif line.startswith("msgstr "):
                m = re.match(r'msgstr "(.*)"', line)
                if m:
                    msgstr = m.group(1)
        if msgid is not None and msgstr is not None:
            entries[msgid] = msgstr
    return entries

hi_entries = parse_po("locale/hi/LC_MESSAGES/django.po")
mr_entries = parse_po("locale/mr/LC_MESSAGES/django.po")
gu_entries = parse_po("locale/gu/LC_MESSAGES/django.po")

print(f"HI entries: {len(hi_entries)}")
print(f"MR entries: {len(mr_entries)}")
print(f"GU entries: {len(gu_entries)}")

test_terms = ["Invoices", "Dashboard", "Settings", "Reports", "Company Overview", "Sales & Billing", "GST", "Payment"]
for t in test_terms:
    print(f"'{t}' -> HI: '{hi_entries.get(t)}' | MR: '{mr_entries.get(t)}' | GU: '{gu_entries.get(t)}'")

