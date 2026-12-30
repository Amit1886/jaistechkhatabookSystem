python3 -c "
import os
import sys

# Find all Python apps in the project base directory
base_path = r'C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem'
apps_list = []

# Skip hidden and data dirs
for root, dirs, files in os.walk(base_path):
    rel_dir = os.path.relpath(root, base_path)
    if 'data' in rel_dir.lower() or 'cache' in rel_dir.lower():
        continue
    
    # Check for app.py files
    for f in files:
        if 'app.py' in f.lower() or '_app.py' in f.lower():
            full_name = os.path.join(root, f).split('/')[-1]
            apps_list.append(full_name)

print('DJANGO APPS FOUND:')
for app in sorted(set(apps_list)):
    print(f'  {app}')
"
