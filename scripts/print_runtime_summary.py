import json

d = json.load(open('scripts/increment2_runtime_results.json', encoding='utf-8'))
print(f"Total Forms Tested: {d['forms_tested']}")
print(f"Total Form Fields Tested: {d['fields_tested']}")

print("\n--- CSV Export Status Codes & Headers ---")
for c in d['csv_details']:
    print(f"Endpoint: {c['endpoint']}")
    for l in ['en', 'hi', 'mr', 'gu']:
        sc = c['locales'][l].get('status_code')
        fl = c['locales'][l].get('first_line', '')[:60]
        print(f"  [{l.upper()}] HTTP {sc} | Header: {fl}")

print("\n--- Print & Template Views ---")
for p in d['print_details']:
    print(f"View: {p['template_view']}")
    for l in ['en', 'hi', 'mr', 'gu']:
        sc = p['locales'][l].get('status_code')
        length = p['locales'][l].get('length')
        print(f"  [{l.upper()}] HTTP {sc} | Bytes: {length}")

