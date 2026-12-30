import os
import sys
import subprocess
import hashlib
from pathlib import Path

REPO_ROOT = Path("C:/Users/hp/Pictures/gethub project/jaistechkhatabookSystem")
os.chdir(REPO_ROOT)

print("=== Task 1: Inspect 11 Database Backup Files ===")

backup_dir = REPO_ROOT / "_appdata" / "backups"
backups = []
if backup_dir.exists():
    for f in sorted(backup_dir.iterdir()):
        if f.is_file():
            rel_p = str(f.relative_to(REPO_ROOT)).replace('\\', '/')
            size = f.stat().st_size
            h = hashlib.sha256()
            with open(f, 'rb') as fp:
                while chunk := fp.read(65536):
                    h.update(chunk)
            sha256 = h.hexdigest()
            
            # Check git status -uall
            proc_status = subprocess.run(['git', 'status', '--porcelain', '-uall', rel_p], capture_output=True, text=True)
            in_status = proc_status.stdout.strip()
            
            # Check if ignored by git
            proc_check_ignore = subprocess.run(['git', 'check-ignore', '-v', rel_p], capture_output=True, text=True)
            ignored_rule = proc_check_ignore.stdout.strip()
            is_ignored = proc_check_ignore.returncode == 0
            
            # Check if tracked in git history
            proc_log = subprocess.run(['git', 'log', '--oneline', '-n', '1', '--', rel_p], capture_output=True, text=True)
            tracked_in_history = bool(proc_log.stdout.strip())
            
            backups.append({
                'path': rel_p,
                'size': size,
                'sha256': sha256,
                'in_git_status_uall': in_status,
                'is_ignored': is_ignored,
                'ignored_rule': ignored_rule,
                'tracked_in_history': tracked_in_history,
                'primary_governance_classification': 'Operational Safety Database Backup (Locally Ignored / Preserved)'
            })

print(f"Total backups found in _appdata/backups: {len(backups)}")
for b in backups:
    print(f"- {b['path']} ({b['size']} bytes) | Ignored: {b['is_ignored']} ({b['ignored_rule']}) | in_status: '{b['in_git_status_uall']}'")

# Reconcile with 2,968 inventory:
# Are these in git status -uall?
proc_all = subprocess.run(['git', 'status', '--porcelain=v1', '-uall'], capture_output=True, text=True)
status_lines = proc_all.stdout.splitlines()
untracked_set = set()
for l in status_lines:
    if l.startswith('??'):
        untracked_set.add(l[3:].strip().replace('"', '').replace('\\', '/'))

backups_in_untracked = [b['path'] for b in backups if b['path'] in untracked_set]
print(f"Backups present in git status -uall untracked set: {len(backups_in_untracked)}")

import json
os.makedirs('_appdata/forensics', exist_ok=True)
with open('_appdata/forensics/step73_55c_backups_audit.json', 'w', encoding='utf-8') as f:
    json.dump({
        'backups_count': len(backups),
        'backups_in_untracked_count': len(backups_in_untracked),
        'explanation': (
            "The 11 backups are located in _appdata/backups/. They are matched by .gitignore rule "
            "'_appdata/' and therefore return exit code 0 from git check-ignore. Consequently, they do NOT "
            "appear in standard git status --porcelain=v1 -uall (0 of 11 are in the 2,968 count). In Step 73.55A "
            "secondary audit (step73_55a_secrets_deepdive.py), the disk was scanned for .sqlite3 files in _appdata/ "
            "which found these 11 files, yielding 808 + 11 = 819 sensitive candidates. This precisely explains "
            "why they are in the sensitive asset audit but excluded from the 2,968 git untracked count."
        ),
        'backups': backups
    }, f, indent=2)

print("Saved backups audit to _appdata/forensics/step73_55c_backups_audit.json")
