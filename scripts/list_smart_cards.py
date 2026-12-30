import re

with open('accounts/templates/accounts/dashboard.html', 'r', encoding='utf-8', errors='ignore') as f:
    text = f.read()

matches = list(re.finditer(r'<div[^>]+class=["\'][^"\']*smart-card[^"\']*["\'][^>]*>', text))
print(f"Total smart cards: {len(matches)}")
for i, m in enumerate(matches):
    start = m.start()
    header_m = re.search(r'<h[1-6][^>]*>(.*?)</h[1-6]>', text[start:start+1200], re.DOTALL)
    header = re.sub(r'<[^>]+>', '', header_m.group(1)).strip() if header_m else "No header"
    header = " ".join(header.split())
    id_m = re.search(r'id=["\']([^"\']+)["\']', m.group(0))
    div_id = id_m.group(1) if id_m else "no-id"
    print(f"{i+1:2d}. id={div_id:40s} | header={header[:70]}")
