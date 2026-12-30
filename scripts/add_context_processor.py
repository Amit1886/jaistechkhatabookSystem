with open('khatapro/settings.py', 'r', encoding='utf-8') as f:
    c = f.read().replace('\r\n', '\n')

target = '"saas.context_processors.feature_flags",'
replacement = '"saas.context_processors.feature_flags",\n                "core.context_processors.page_runtime_context",'

if target in c:
    c = c.replace(target, replacement)
    with open('khatapro/settings.py', 'w', encoding='utf-8') as f:
        f.write(c)
    print("SUCCESS: Context processor added to settings.py")
else:
    print("TARGET NOT FOUND")

