import json
import os

base_dir = os.path.dirname(os.path.abspath(__file__))
json_path = os.path.join(base_dir, 'phase16_discovery_results.json')
d = json.load(open(json_path, encoding='utf-8'))
form_files = set(x['file'] for x in d['forms'])
print(f"Unique form files ({len(form_files)}):")
for f in sorted(form_files):
    items = [x for x in d['forms'] if x['file'] == f]
    print(f"  {f}: {len(items)} untranslated attributes")

print("\nPrint templates with untranslated content:")
for p in d['print_templates']:
    if p['total_untranslated_samples'] > 0 or not p['has_i18n']:
        print(f"  {p['file']} (i18n: {p['has_i18n']}, untranslated samples: {p['total_untranslated_samples']})")

print("\nExport services:")
for e in d['export_services']:
    print(f"  {e['file']} (headers: {e['has_header_definition']}, gettext: {e['has_gettext']})")

print("\nJS Dialogs:")
for j in d['js_dialogs']:
    print(f"  {j['file']}:{j['line']} - {j['type']}('{j['text']}')")
