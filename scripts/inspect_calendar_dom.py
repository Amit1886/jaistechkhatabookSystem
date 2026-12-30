import re

with open('calendar_response.html', 'r', encoding='utf-8') as f:
    html = f.read()

print("HTML Length:", len(html))

# Find link tags
links = re.findall(r'<link\s+[^>]*rel=["\']stylesheet["\'][^>]*>', html, re.I)
print("\nLinked stylesheets:")
for l in links:
    href = re.search(r'href=["\']([^"\']+)["\']', l)
    if href:
        print(" ", href.group(1))

# Check layout containers around calendar-page
idx = html.find('calendar-page')
start = max(0, idx - 1000)
end = min(len(html), idx + 500)
print("\nContext around calendar-page:")
print(html[start:end])
