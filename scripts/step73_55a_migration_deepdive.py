import os
import sys
import json
import subprocess
from pathlib import Path

REPO_ROOT = Path("C:/Users/hp/Pictures/gethub project/jaistechkhatabookSystem")
os.chdir(REPO_ROOT)

# Run manage.py showmigrations
proc = subprocess.run(
    [sys.executable, 'manage.py', 'showmigrations'],
    stdout=subprocess.PIPE,
    stderr=subprocess.PIPE,
    text=True,
    encoding='utf-8',
    errors='replace'
)

showmigrations_output = proc.stdout
print(f"showmigrations exit code: {proc.returncode}")

# Parse showmigrations
# Format:
# app_name
#  [X] 0001_initial
#  [ ] 0002_some_migration
applied_migrations = {}
unapplied_migrations = {}

current_app = None
for line in showmigrations_output.splitlines():
    if not line:
        continue
    if not line.startswith(" ") and not line.startswith("\t"):
        current_app = line.strip()
        applied_migrations[current_app] = []
        unapplied_migrations[current_app] = []
    else:
        trimmed = line.strip()
        if trimmed.startswith("[X]"):
            mig_name = trimmed[3:].strip()
            applied_migrations[current_app].append(mig_name)
        elif trimmed.startswith("[ ]"):
            mig_name = trimmed[3:].strip()
            unapplied_migrations[current_app].append(mig_name)

# Find all untracked migration files from inventory
with open('_appdata/forensics/step73_55a_complete_untracked_inventory.json', 'r', encoding='utf-8') as f:
    inv = json.load(f)

untracked_migrations = [x for x in inv['items'] if x['classification'] == 'Django migrations']

print(f"Untracked migration files count: {len(untracked_migrations)}")

migration_analysis = []

for um in untracked_migrations:
    p = um['path']
    # Format e.g.: whatsapp/migrations/0008_hub_provider_states.py
    parts = p.split('/')
    app = parts[0]
    filename = parts[-1]
    mig_name = filename[:-3] if filename.endswith('.py') else filename
    
    # Check if in applied or unapplied
    status_in_db = "NOT_IN_SHOWMIGRATIONS"
    if app in applied_migrations:
        if mig_name in applied_migrations[app]:
            status_in_db = "APPLIED"
        elif mig_name in unapplied_migrations.get(app, []):
            status_in_db = "UNAPPLIED"
    
    # Read dependencies inside migration file
    full_path = REPO_ROOT / p
    deps = []
    try:
        with open(full_path, 'r', encoding='utf-8', errors='ignore') as mf:
            mcontent = mf.read()
            import re
            m = re.search(r'dependencies\s*=\s*\[(.*?)\]', mcontent, re.DOTALL)
            if m:
                raw_deps = m.group(1).strip()
                deps = [d.strip() for d in raw_deps.split('\n') if d.strip()]
    except Exception as e:
        deps = [f"ERROR: {e}"]

    migration_analysis.append({
        'app': app,
        'migration_file': p,
        'migration_name': mig_name,
        'status_in_db': status_in_db,
        'dependencies': deps,
        'size': um['size'],
        'sha256': um['sha256']
    })

# Summarize by app and status
apps_summary = {}
for ma in migration_analysis:
    app = ma['app']
    apps_summary.setdefault(app, {'applied': 0, 'unapplied': 0, 'not_in_show': 0, 'files': []})
    if ma['status_in_db'] == 'APPLIED':
        apps_summary[app]['applied'] += 1
    elif ma['status_in_db'] == 'UNAPPLIED':
        apps_summary[app]['unapplied'] += 1
    else:
        apps_summary[app]['not_in_show'] += 1
    apps_summary[app]['files'].append(ma['migration_name'])

print("\n--- Migration Analysis Summary by App ---")
for app, data in sorted(apps_summary.items()):
    print(f"App: {app} | Total untracked: {len(data['files'])} | Applied: {data['applied']} | Unapplied: {data['unapplied']} | Not in show: {data['not_in_show']}")
    for f in data['files']:
        print(f"    - {f}")

# Also check django check --deploy or makemigrations --dry-run
chk_proc = subprocess.run(
    [sys.executable, 'manage.py', 'makemigrations', '--dry-run'],
    stdout=subprocess.PIPE,
    stderr=subprocess.PIPE,
    text=True,
    encoding='utf-8',
    errors='replace'
)
print("\n--- makemigrations --dry-run output ---")
print(chk_proc.stdout)
if chk_proc.stderr:
    print("Stderr:", chk_proc.stderr)

with open('_appdata/forensics/step73_55a_migration_audit.json', 'w', encoding='utf-8') as f:
    json.dump({
        'untracked_migrations_count': len(migration_analysis),
        'apps_summary': apps_summary,
        'migration_analysis': migration_analysis,
        'makemigrations_dry_run': chk_proc.stdout,
        'makemigrations_dry_run_stderr': chk_proc.stderr
    }, f, indent=2)

print("Saved migration audit to _appdata/forensics/step73_55a_migration_audit.json")
