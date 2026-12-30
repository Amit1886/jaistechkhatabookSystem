import re

with open('accounts/templates/accounts/dashboard.html', 'r', encoding='utf-8', errors='ignore') as f:
    text = f.read()

print("--- RELEVANT DIV IDs ---")
for m in re.finditer(r'<div[^>]+id=["\']([^"\']+)["\'][^>]*>', text):
    div_id = m.group(1)
    if any(k in div_id.lower() for k in ['supplier', 'vendor', 'procure', 'purchase', 'reorder', 'slider', 'tab', 'hub']):
        print(f"Div ID: {div_id}")

print("\n--- RELEVANT TABS / SLIDERS / BUTTONS ---")
for m in re.finditer(r'<(?:button|a|li)[^>]+(?:id|class)=["\']([^"\']+)["\'][^>]*>(.*?)</(?:button|a|li)>', text, re.DOTALL):
    cls_or_id = m.group(1)
    inner = re.sub(r'<[^>]+>', '', m.group(2)).strip()
    if any(k in (cls_or_id + inner).lower() for k in ['supplier', 'vendor', 'procure', 'purchase', 'slider', 'tab', 'hub']):
        print(f"Tag: id/class={cls_or_id[:40]} | text={inner[:50]}")
