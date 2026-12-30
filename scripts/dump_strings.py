import scripts.check_remediated_trans as crt
import json

strings = sorted(list(crt.extracted_strings))
with open('scripts/all_extracted_strings.json', 'w', encoding='utf-8') as f:
    json.dump(strings, f, ensure_ascii=False, indent=2)

print(f"Dumped {len(strings)} strings to scripts/all_extracted_strings.json")

