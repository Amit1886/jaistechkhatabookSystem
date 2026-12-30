import os
import sys
from pathlib import Path

# Set path manually since Python3 might have issues with escaped quotes
sys.path.insert(0, str(Path(__file__).parent / "c" / "Users" / "hp" / "Pictures" / "gethub project" / "jaistechkhatabookSystem"))

def is_django_app(path):
    """Check if path looks like a Django app module"""
    try:
        with open(path, 'r', errors='ignore') as f:
            content = f.read(100)
            # Look for Django patterns
            return any(pattern in content.lower() for pattern in [
                'class', 'module =', 'app =', 
                b'def app', b'@app', b'app_router',
                '__all__', '__version__',
                '__main__', '__file__',
                '@api_router', '__all__'])
    except:
        return False

# Base path from module inventory
base_dir = r"C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem"

print("=" * 70)
print("IN-PROJECT DJANGO APPS DISCOVERY")
print("=" * 70)

apps = []
for entry in Path(base_dir).rglob("*"):
    if not entry.is_file() or "data" in str(entry.relative_to(base_dir)).lower():
        continue
    
    path = str(entry.relative_to(base_dir))
    name = path.split("\\")[-1].replace(".py", "")
    
    if is_django_app(path):
        app_name = name.split("_")[0] or "unknown"
        apps.append(app_name)

print("\nCandidate Django Apps:")
for app in sorted(set(apps)):
    print(f"  {app}")
    try:
        with open(str(Path(base_dir, app + ".py")), 'r') as f:
            content = f.read(100)
            if 'class' in content.lower() or 'def app' in content.lower():
                print(f"      ✓ Has Django framework code")
    except:
        pass
PYTHON_SCRIPT
