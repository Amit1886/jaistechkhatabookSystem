import subprocess
import os
import sys
import json
import hashlib
import datetime
from pathlib import Path

REPO_ROOT = Path("C:/Users/hp/Pictures/gethub project/jaistechkhatabookSystem")
os.chdir(REPO_ROOT)

print(f"Working directory: {os.getcwd()}")

# 1. Run git status --porcelain=v1 -uall
proc = subprocess.run(
    ['git', 'status', '--porcelain=v1', '-uall'],
    stdout=subprocess.PIPE,
    stderr=subprocess.PIPE,
    text=True,
    encoding='utf-8',
    errors='replace'
)

if proc.returncode != 0:
    print(f"Error running git status: {proc.stderr}")
    sys.exit(1)

lines = proc.stdout.splitlines()

tracked_modified = []
untracked_files = []

for line in lines:
    if not line:
        continue
    status = line[:2]
    rel_path = line[3:].strip()
    if rel_path.startswith('"') and rel_path.endswith('"'):
        import ast
        try:
            rel_path = ast.literal_eval(rel_path)
        except Exception:
            rel_path = rel_path[1:-1]
    
    if status == '??':
        untracked_files.append(rel_path)
    else:
        tracked_modified.append({'status': status, 'path': rel_path})

print(f"Total entries: {len(lines)}")
print(f"Tracked modified: {len(tracked_modified)}")
print(f"Untracked files (-uall): {len(untracked_files)}")

# Save initial breakdown
summary_data = {
    'branch': subprocess.check_output(['git', 'rev-parse', '--abbrev-ref', 'HEAD'], text=True).strip(),
    'head': subprocess.check_output(['git', 'rev-parse', 'HEAD'], text=True).strip(),
    'tracked_count': len(tracked_modified),
    'untracked_count': len(untracked_files),
    'tracked_modified': tracked_modified
}

os.makedirs('_appdata/forensics', exist_ok=True)
with open('_appdata/forensics/step73_55a_tracked_modified.json', 'w', encoding='utf-8') as f:
    json.dump(summary_data, f, indent=2)

print("Saved tracked_modified to _appdata/forensics/step73_55a_tracked_modified.json")
