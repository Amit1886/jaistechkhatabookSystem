import os
import re

# Scan for Django configuration (simple scan without Python path issues)
base = r"C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem"

print("=" * 70)
print("DJANGO PROJECT STRUCTURE ANALYSIS")
print("=" * 70)

# Look for common Django app configurations
django_apps = set()

def check_file(path):
    try:
        with open(path, 'r', encoding='utf-8', errors='ignore') as f:
            content = f.read()
        
        # Common Django patterns
        if '@app_router' in content.lower():
            print(f"  @app_router found in: {os.path.basename(path)}")
            return True
        
        if 'django.conf.urls.url' in content.lower() or 'urlpatterns' in content.lower():
            print(f"  urls configuration in: {os.path.basename(path)}")
            return True
        
        if '__all__' in content and hasattr(content, '__len__'):
            print(f"  __all__ defined in: {os.path.basename(path)}")
            return True
        
        # Check for settings (look for common patterns)
        if 'settings.py' in path:
            print(f"  settings.py exists: {os.path.basename(path)}")
        
    except Exception as e:
        pass
    
    return False

# Scan main directories  
main_dirs = ["crm", "core_settings", "content_studio", "video_studio", "media"]

for ad in main_dirs:
    path = os.path.join(base, ad)
    if not os.path.exists(path):
        continue
    
    print(f"\n{ad}:")
    
    # Scan for Python files
    for item in os.listdir(path):
        relname = os.path.relpath(os.path.join(path, item), base).replace("\\", "/")
        
        if '.py' in relname:
            check_file(os.path.join(path, item))

print("\n" + "=" * 70)
print("FINAL SUMMARY")
print("=" * 70)

# Extract potential apps from directory structure
apps = []
for ad in main_dirs:
    subpath = os.path.join(base, ad)
    
    if os.path.isdir(subpath):
        files = [f for f in os.listdir(subpath) if f.endswith('.py') and f != '__init__.py' and f != '__pycache__']
        
        # Check for __main__.py (Django app entry point)
        if '__main__.py' in subpath:
            apps.append(__import__('os').sepjoin([ad], '__main__.py').replace("\\", "/"))
        
        # Common app.py patterns
        for f in sorted(files[:2]):  # First 2 files to avoid __init__
            if 'app.py' in f.lower() or '_app.py' in f.lower():
                apps.append(f"app({os.path.relpath(os.path.join(subpath, f), base)})")

print("POTENTIAL DJANGO APPS:")
for app in sorted(set(apps)):
    print(f"  {app}")
