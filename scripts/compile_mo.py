"""
Safe pure-Python MO compiler for GNU gettext catalogs in Billentra ERP.
Reads django.po and writes binary compliant django.mo.
"""

import struct
from pathlib import Path


def compile_po_to_mo(po_file: Path, mo_file: Path):
    with open(po_file, "r", encoding="utf-8") as f:
        content = f.read()

    entries = {}
    current_msgid = None
    current_msgstr = None
    state = None

    for raw_line in content.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("msgid "):
            if current_msgid is not None and current_msgstr is not None:
                entries[current_msgid] = current_msgstr
            current_msgid = line[6:].strip('"')
            current_msgstr = None
            state = "msgid"
        elif line.startswith("msgstr "):
            current_msgstr = line[7:].strip('"')
            state = "msgstr"
        elif line.startswith('"') and line.endswith('"'):
            val = line[1:-1]
            if state == "msgid" and current_msgid is not None:
                current_msgid += val
            elif state == "msgstr" and current_msgstr is not None:
                current_msgstr += val

    if current_msgid is not None and current_msgstr is not None:
        entries[current_msgid] = current_msgstr

    # Process and decode unicode escape sequences
    processed = {}
    for k, v in entries.items():
        if not k:
            continue
        clean_k = k.replace('\\"', '"').replace('\\n', '\n')
        clean_v = v.replace('\\"', '"').replace('\\n', '\n')
        processed[clean_k] = clean_v

    header_val = (
        f"Project-Id-Version: Billentra ERP 2.0\n"
        f"MIME-Version: 1.0\n"
        f"Content-Type: text/plain; charset=UTF-8\n"
        f"Content-Transfer-Encoding: 8bit\n"
        f"Language: {po_file.parent.parent.name}\n"
        f"Plural-Forms: nplurals=2; plural=(n != 1);\n"
    )
    processed[""] = header_val

    keys = sorted(processed.keys())
    num_strings = len(keys)

    header_size = 7 * 4
    orig_table_size = num_strings * 8
    trans_table_size = num_strings * 8

    orig_table_offset = header_size
    trans_table_offset = orig_table_offset + orig_table_size

    data_offset = trans_table_offset + trans_table_size

    orig_data = bytearray()
    trans_data = bytearray()
    orig_entries = []
    trans_entries = []

    for k in keys:
        v = processed[k]
        k_bytes = k.encode("utf-8") + b"\x00"
        orig_entries.append((len(k_bytes) - 1, data_offset + len(orig_data)))
        orig_data.extend(k_bytes)

    trans_offset_base = data_offset + len(orig_data)
    for k in keys:
        v = processed[k]
        v_bytes = v.encode("utf-8") + b"\x00"
        trans_entries.append((len(v_bytes) - 1, trans_offset_base + len(trans_data)))
        trans_data.extend(v_bytes)

    mo_data = bytearray()
    mo_data.extend(struct.pack("<I", 0x950412DE))
    mo_data.extend(struct.pack("<I", 0))
    mo_data.extend(struct.pack("<I", num_strings))
    mo_data.extend(struct.pack("<I", orig_table_offset))
    mo_data.extend(struct.pack("<I", trans_table_offset))
    mo_data.extend(struct.pack("<I", 0))
    mo_data.extend(struct.pack("<I", 0))

    for length, offset in orig_entries:
        mo_data.extend(struct.pack("<II", length, offset))

    for length, offset in trans_entries:
        mo_data.extend(struct.pack("<II", length, offset))

    mo_data.extend(orig_data)
    mo_data.extend(trans_data)

    mo_file.parent.mkdir(parents=True, exist_ok=True)
    with open(mo_file, "wb") as f:
        f.write(mo_data)
    print(f"Successfully compiled {num_strings} messages into: {mo_file} ({len(mo_data)} bytes)")


if __name__ == "__main__":
    base = Path(r"C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem")
    for lang in ["hi", "mr", "gu"]:
        po = base / "locale" / lang / "LC_MESSAGES" / "django.po"
        mo = base / "locale" / lang / "LC_MESSAGES" / "django.mo"
        if po.exists():
            compile_po_to_mo(po, mo)
