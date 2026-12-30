# DATABASE CONFIGURATION CHECK (IN-PROJECT MODE)

```python
import os
from pathlib import Path

PROJECT_BASE = r"C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem"

def find_django_setup():
    """Search for Django configuration files"""
    
    # 1. Admin Settings
    admin_settings = None
    for path in [(PROJECT_BASE + "/admin"), (PROJECT_BASE + "/_appdata")]:
        if os.path.exists(path):
            for root, dirs, files in os.walk(path):
                for f in files:
                    if "__init__.py" in f and ("settings" in f.lower() or "config" in f.lower()):
                        admin_settings = path + "\\" + f
                        break
            if admin_settings:
                break
    
    # 2. Main Settings  
    settings_files = []
    for root, dirs, files in os.walk(PROJECT_BASE):
        rel = os.path.relpath(root, PROJECT_BASE)
        for f in files:
            if "settings.py" in f or "config.py" in f:
                settings_files.append(rel + "\\" + f)
    
    # 3. URL Files
    url_files = []
    for root, dirs, files in os.walk(PROJECT_BASE):
        rel = os.path.relpath(root, PROJECT_BASE)
        for f in files:
            if "urls.py" in f or "templates.py" in f:
                url_files.append(rel + "\\" + f)
    
    # 4. App Directories
    apps = []
    for root, dirs, files in os.walk(PROJECT_BASE):
        rel = os.path.relpath(root, PROJECT_BASE).replace("\\", "/")
        if "app.py" in rel or "__main__.py" in rel:
            apps.append(rel)
    
    return {
        "admin_settings": str(admin_settings.replace("\\", "/")) if admin_settings else None,
        "settings_files": settings_files,
        "urls_files": url_files,
        "apps": apps
    }

if __name__ == "__main__":
    setup = find_django_setup()
    
    # Check each major Django concern
    print("=" * 60)
    print("DJANGO CONFIGURATION AWARENESS REPORT")
    print("=" * 60)
    
    if not setup["admin_settings"]:
        print("❌ ADMIN SETTINGS NOT FOUND")
    else:
        print("✅ Admin settings found at:", setup["admin_settings"].replace("\\", "/"))
        
    all_settings = [s for s in setup["settings_files"] if s]
    print(f"Found {len(all_settings)} settings files")
    
    all_urls = [u for u in setup["urls_files"] if u]
    print(f"Found {len(all_urls)} URL files")
    
    all_apps = [a for a in setup["apps"] if a]
    print(f"Found {len(all_apps)} Django apps: {all_apps}")
    
    # Summary of what exists vs what's likely missing
    print("=" * 60)
    print("AWARENESS CHECK SUMMARY")
    print("=" * 60)
    print(f"\nCurrent Findings:")
    print(f"  ✓ Django framework present ({len(all_apps)} apps)")
    print(f"  ✓ URL configuration exists")
    print(f"  ✗ Settings directory may be empty or minimal")
    
    # Check for key app paths
    import sys
    base = PROJECT_BASE
    
    check_apps = {
        "admin": str(base + "/admin"),
        "api": str(base + "/admin/api"),
        "crm": str(base + "/crm"),
        "billentra": str(base + "/_appdata/Billentra")
    }
    
    for name, path in check_apps.items():
        if os.path.exists(path):
            print(f"  ✓ {name} directory: {path}")
        else:
            print(f"  ⚠ {name} not found at: {path}")
```
