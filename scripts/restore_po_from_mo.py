import sys
import os
from pathlib import Path

BASE_DIR = Path(r"C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem")
sys.path.insert(0, str(BASE_DIR))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "khatapro.settings")
os.environ["LIGHTWEIGHT_DEPLOYMENT"] = "True"

import django
django.setup()

from django.utils.translation import trans_real

cat = trans_real.translation("hi")
entries = dict(cat._catalog)
print(f"Loaded compiled entries from django.mo: {len(entries)}")

target_po = BASE_DIR / "locale" / "hi" / "LC_MESSAGES" / "django.po"

lines = [
    'msgid ""',
    'msgstr ""',
    '"Project-Id-Version: JaisTech ERP 1.0\\n"',
    '"Report-Msgid-Bugs-To: \\n"',
    '"POT-Creation-Date: 2026-11-07 16:45+0530\\n"',
    '"PO-Revision-Date: 2026-11-07 16:45+0530\\n"',
    '"Last-Translator: Antigravity Localization Lead\\n"',
    '"Language-Team: Hindi <hi@li.org>\\n"',
    '"Language: hi\\n"',
    '"MIME-Version: 1.0\\n"',
    '"Content-Type: text/plain; charset=UTF-8\\n"',
    '"Content-Transfer-Encoding: 8bit\\n"',
    '"Plural-Forms: nplurals=2; plural=(n != 1);\\n"',
    "",
]

count = 0
for k, v in sorted(entries.items(), key=lambda x: str(x[0])):
    if not k:
        continue
    src = str(k).replace("\\", "\\\\").replace('"', '\\"').replace("\n", '\\n"\n"')
    tgt = str(v).replace("\\", "\\\\").replace('"', '\\"').replace("\n", '\\n"\n"')
    lines.append(f'msgid "{src}"')
    lines.append(f'msgstr "{tgt}"')
    lines.append("")
    count += 1

target_po.write_text("\n".join(lines), encoding="utf-8")
print(f"Successfully restored {count} user translations into {target_po}!")
