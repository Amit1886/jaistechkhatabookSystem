import re

with open('calendar_response.html', 'r', encoding='utf-8') as f:
    html = f.read()

# Replace static paths with absolute file paths
# e.g. /static/css/calendar.css -> file:///C:/Users/hp/Pictures/gethub project/jaistechkhatabookSystem/static/css/calendar.css
base_static = 'file:///C:/Users/hp/Pictures/gethub project/jaistechkhatabookSystem/static/'

# Replace /static/
html_fixed = re.sub(r'href="/static/', f'href="{base_static}', html)
html_fixed = re.sub(r'src="/static/', f'src="{base_static}', html_fixed)

with open('calendar_local.html', 'w', encoding='utf-8') as f:
    f.write(html_fixed)

print('Written calendar_local.html with absolute file:/// static asset links!')

