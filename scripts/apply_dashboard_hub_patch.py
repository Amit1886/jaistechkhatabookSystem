p = r'C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem\enterprise_control_center\views.py'
with open(p, 'r', encoding='utf-8') as f:
    c = f.read()

with open(r'C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem\scripts\patch_dashboard_hub_view.py', 'r', encoding='utf-8') as f:
    patch = f.read()

idx1 = c.find('def dashboard_hub(request):')
idx2 = c.find('@login_required\n@permission_required("rbac.view_branch"')
assert idx1 != -1 and idx2 != -1, f"Indices: {idx1}, {idx2}"

c2 = c[:idx1] + patch + "\n\n\n" + c[idx2:]
with open(p, 'w', encoding='utf-8') as f:
    f.write(c2)

print("SUCCESSFULLY APPLIED PATCH")

