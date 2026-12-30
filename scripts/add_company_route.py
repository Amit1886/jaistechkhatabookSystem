import re

file_path = 'khatapro/urls.py'
with open(file_path, 'r', encoding='utf-8') as f:
    content = f.read()

target = 'path("settings/", include(("core_settings.urls", "core_settings"), namespace="core_settings")),'
if target in content and 'path("company/"' not in content:
    replacement = target + '\n    path("company/", include(("core_settings.company_urls", "company"), namespace="company")),'
    content = content.replace(target, replacement, 1)
    with open(file_path, 'w', encoding='utf-8') as f:
        f.write(content)
    print("SUCCESS: Registered /company/ route in khatapro/urls.py")
else:
    print("ALREADY_EXISTS_OR_NOT_FOUND")

