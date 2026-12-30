p = r'C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem\core_settings\views.py'
with open(p, 'r', encoding='utf-8') as f:
    c = f.read()

target = 'return redirect("settings")'
replacement = 'return redirect("core_settings:dashboard")'

assert target in c, "Target not found"
c2 = c.replace(target, replacement, 1)

with open(p, 'w', encoding='utf-8') as f:
    f.write(c2)

print("SUCCESS: Fixed redirect to core_settings:dashboard")

