import os, re, json
from pathlib import Path

p = Path('jaistechkhatabookSystem/static/js')
js_files = sorted(list(p.glob('*.js')))

audit_results = {}

dialog_pattern = re.compile(r'\b(alert|confirm|prompt)\s*\(')
trans_pattern = re.compile(r'\b(gettext|_tr|django\.gettext)\s*\(')

for f in js_files:
    text = f.read_text(encoding='utf-8', errors='ignore')
    dialog_matches = dialog_pattern.findall(text)
    trans_matches = trans_pattern.findall(text)
    
    # check for ajax error/success handlers
    has_ajax = 'fetch(' in text or '$.ajax(' in text or 'XMLHttpRequest' in text
    
    audit_results[f.name] = {
        'lines': len(text.splitlines()),
        'size_bytes': len(text),
        'dialog_calls': len(dialog_matches),
        'dialog_types': list(set(dialog_matches)),
        'trans_calls': len(trans_matches),
        'has_ajax': has_ajax,
    }

print(f"Audited {len(audit_results)} primary JS files.")
total_dialogs = sum(x['dialog_calls'] for x in audit_results.values())
print(f"Total hardcoded dialog calls (alert/confirm/prompt): {total_dialogs}")

for name, d in audit_results.items():
    if d['dialog_calls'] > 0:
        print(f"  {name:30}: {d['dialog_calls']} dialogs ({d['dialog_types']})")

with open('jaistechkhatabookSystem/scripts/increment5_js_audit.json', 'w', encoding='utf-8') as out:
    json.dump(audit_results, out, indent=2)

