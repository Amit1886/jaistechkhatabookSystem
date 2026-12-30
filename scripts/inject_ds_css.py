import os, re

f = r'c:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem\templates\core\base_ui.html'
with open(f, 'rb') as fp:
    content = fp.read().decode('utf-8')

old_str = "    <link rel=\"stylesheet\" href=\"{% static 'css/enterprise_evolution.css' %}?v=20260512a\">\r\n    {% block extra_css %}{% endblock %}"
new_str = "    <link rel=\"stylesheet\" href=\"{% static 'css/enterprise_evolution.css' %}?v=20260512a\">\r\n    <link rel=\"stylesheet\" href=\"{% static 'css/ds_system.css' %}?v=20261029a\">\r\n    {% block extra_css %}{% endblock %}"

if old_str in content:
    content = content.replace(old_str, new_str, 1)
    with open(f, 'wb') as fp:
        fp.write(content.encode('utf-8'))
    print("SUCCESS: ds_system.css injected into base_ui.html")
else:
    print("NOT FOUND. Searching for nearest match...")
    idx = content.find("enterprise_evolution.css")
    print(repr(content[max(0,idx-5):idx+80]))

