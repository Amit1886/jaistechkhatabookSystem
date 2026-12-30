from pathlib import Path
import re
from scripts.compile_mo import compile_po_to_mo
from scripts.vocab_data import VOCAB_MAP

LOCALES = {
    "hi": 0,
    "mr": 1,
    "gu": 2,
}

def update_catalog(lang: str, idx: int):
    po_path = Path("locale") / lang / "LC_MESSAGES" / "django.po"
    if not po_path.exists():
        print(f"Catalog not found: {po_path}")
        return

    content = po_path.read_text(encoding="utf-8")
    existing_msgids = set(re.findall(r'^msgid\s+"(.*)"', content, flags=re.MULTILINE))

    appended = 0
    new_blocks = []
    for msgid, translations in VOCAB_MAP.items():
        if msgid not in existing_msgids:
            msgstr = translations[idx].replace('"', '\\"')
            clean_msgid = msgid.replace('"', '\\"')
            block = f'\nmsgid "{clean_msgid}"\nmsgstr "{msgstr}"\n'
            new_blocks.append(block)
            appended += 1

    if new_blocks:
        updated_content = content.rstrip() + "\n" + "".join(new_blocks)
        po_path.write_text(updated_content, encoding="utf-8")
        print(f"[{lang.upper()}] Appended {appended} new translation pairs to {po_path}")
    else:
        print(f"[{lang.upper()}] All vocabulary items already present in {po_path}")

    # Compile MO
    mo_path = po_path.with_suffix(".mo")
    compile_po_to_mo(po_path, mo_path)
    print(f"[{lang.upper()}] Successfully compiled {mo_path}")

if __name__ == "__main__":
    for lang, idx in LOCALES.items():
        update_catalog(lang, idx)
