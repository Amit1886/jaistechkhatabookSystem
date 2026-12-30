with open('khatapro/settings.py', 'r', encoding='utf-8') as f:
    c = f.read().replace('\r\n', '\n')

target = '"core_settings.middleware.FeatureGateMiddleware",'
replacement = '"core_settings.middleware.FeatureGateMiddleware",\n    "core.middleware.PageRuntimeEnforcementMiddleware",'

if target in c:
    c = c.replace(target, replacement)
    with open('khatapro/settings.py', 'w', encoding='utf-8') as f:
        f.write(c)
    print("SUCCESS: PageRuntimeEnforcementMiddleware added to settings.py")
else:
    print("TARGET NOT FOUND")

