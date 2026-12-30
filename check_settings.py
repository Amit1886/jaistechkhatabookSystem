import os

# Simple check function
def has_django(content_lines):
    """Check for Django app patterns"""
    try:
        with open(content.lines[0].split(chr(10))[0]) as f:
            content = f.read()
        return 'app_router' in content.lower() or __all__ in content or '__main__' in content
    except Exception:
        return False

# Base directory and search for settings.py
base_dir = r"C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem"
print("=" * 70)
print("SETTING.PY FILES FOUND")
print("=" * 70)

# List all potential settings files
import shutil
for root, dirs, files in os.walk(base_dir):
    rel = str(root).replace(str(base_dir), '').replace("\\", "/")
    
    # Skip certain directories
    if 'data' in rel.lower() or '__py__' in str(root).lower():
        continue
    
    for item in files:
        relpath = os.path.relpath(os.path.join(root, item), base_dir)
        
        # Check content for patterns
        try:
            with open(r"{}/{}".format(relpath, item), 'r') as f:
                lines = f.readlines()[-5:]  # Last 5 lines
            
            if any('Django' in l.lower() or app_router in l or '__all__' in l for l in lines):
                print("{} - ".format(relpath))
        except Exception:
            pass
