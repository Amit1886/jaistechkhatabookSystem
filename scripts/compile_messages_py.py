"""
Pure Python msgfmt implementation to compile .po to .mo files.
Origin: Python Tools/i18n/msgfmt.py
"""
import sys
import os
import struct
import array

def generate(po_path, mo_path):
    ID = 1
    STR = 2

    lines = open(po_path, 'r', encoding='utf-8').readlines()
    section = None
    msgid = []
    msgstr = []
    messages = {}

    for l in lines:
        l = l.strip()
        if not l or l.startswith('#'):
            continue
        if l.startswith('msgid "'):
            if section == STR:
                messages[''.join(msgid)] = ''.join(msgstr)
                msgid = []
                msgstr = []
            section = ID
            l = l[7:-1]
            msgid.append(eval('"' + l + '"'))
        elif l.startswith('msgstr "'):
            section = STR
            l = l[8:-1]
            msgstr.append(eval('"' + l + '"'))
        elif l.startswith('"') and l.endswith('"'):
            l = l[1:-1]
            if section == ID:
                msgid.append(eval('"' + l + '"'))
            elif section == STR:
                msgstr.append(eval('"' + l + '"'))

    if section == STR:
        messages[''.join(msgid)] = ''.join(msgstr)

    # Compute binary representation
    keys = sorted(messages.keys())
    offsets = []
    ids = b''
    strs = b''

    for id in keys:
        encoded_id = id.encode('utf-8')
        encoded_str = messages[id].encode('utf-8')
        offsets.append((len(ids), len(encoded_id), len(strs), len(encoded_str)))
        ids += encoded_id + b'\0'
        strs += encoded_str + b'\0'

    keystart = 7 * 4 + 16 * len(keys)
    valuestart = keystart + len(ids)

    koffsets = []
    voffsets = []
    for o1, l1, o2, l2 in offsets:
        koffsets += [l1, o1 + keystart]
        voffsets += [l2, o2 + valuestart]

    output = struct.pack("Iiiiiii",
        0x950412de,       # Magic
        0,                # Version
        len(keys),        # # of entries
        7 * 4,            # start of key index
        7 * 4 + len(keys) * 8, # start of value index
        0, 0              # size and offset of hash table
    )
    output += array.array("i", koffsets).tobytes()
    output += array.array("i", voffsets).tobytes()
    output += ids
    output += strs

    with open(mo_path, 'wb') as f:
        f.write(output)
    print(f"Compiled {len(keys)} messages from {po_path} -> {mo_path}")

if __name__ == '__main__':
    base_locale = "C:/Users/hp/Pictures/gethub project/jaistechkhatabookSystem/locale"
    for lang in ['hi', 'en']:
        po = os.path.join(base_locale, lang, 'LC_MESSAGES', 'django.po')
        mo = os.path.join(base_locale, lang, 'LC_MESSAGES', 'django.mo')
        if os.path.exists(po):
            generate(po, mo)

