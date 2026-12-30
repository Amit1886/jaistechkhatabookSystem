import os
import sys
import json
import subprocess
import collections
from pathlib import Path

REPO_ROOT = Path("C:/Users/hp/Pictures/gethub project/jaistechkhatabookSystem")
os.chdir(REPO_ROOT)

print("=== Task 3: Verify Inventory Uniqueness & Tier Assignment ===")

# Read files
with open('_appdata/forensics/step73_55b_reconciled_inventory.json', 'r', encoding='utf-8') as f:
    rec_data = json.load(f)

items = rec_data['items']
print(f"Total items in reconciled inventory: {len(items)}")

# 1. Uniqueness check
paths = [it['path'] for it in items]
unique_paths = set(paths)
print(f"Total paths: {len(paths)} | Unique paths: {len(unique_paths)}")
if len(paths) != len(unique_paths):
    counts = collections.Counter(paths)
    dupes = [p for p, c in counts.items() if c > 1]
    print(f"Duplicates detected: {dupes}")
else:
    print("Zero duplicate paths in inventory! 100% unique.")

# 2. Check reconciliation against current git status -uall
proc = subprocess.run(['git', 'status', '--porcelain=v1', '-uall'], capture_output=True, text=True, errors='replace')
current_untracked = []
for line in proc.stdout.splitlines():
    if line.startswith('??'):
        p = line[3:].strip()
        if p.startswith('"') and p.endswith('"'):
            import ast
            try:
                p = ast.literal_eval(p)
            except:
                p = p[1:-1]
        current_untracked.append(p.replace('\\', '/'))

print(f"Current live untracked count: {len(current_untracked)}")

missing_in_inventory = set(current_untracked) - unique_paths
extra_in_inventory = unique_paths - set(current_untracked)
print(f"Missing in inventory from current git status: {len(missing_in_inventory)}")
print(f"Extra in inventory not in current git status: {len(extra_in_inventory)}")

print("Newly created files since Step 73.55A snapshot:")
for m in sorted(list(missing_in_inventory)):
    print(f"  + {m}")

# 3. Exact breakdown of Tiers
tier_distribution = collections.Counter([it['primary_governance_tier'] for it in items])
print("\nExact Tier Distribution:")
for t in range(1, 8):
    print(f"  Tier {t}: {tier_distribution[t]} files")

# 4. Reconciliation of Tier 3 (320) vs preliminary (653)
tier3_files = [it['path'] for it in items if it['primary_governance_tier'] == 3]
print(f"\nTotal Tier 3 files: {len(tier3_files)}")

# 5. Exhaustive List of 23 Tier 7 Files
tier7_files = [it for it in items if it['primary_governance_tier'] == 7]
print(f"\nTotal Tier 7 (Unknown / Requires Approval) files: {len(tier7_files)}")
print("--- 23 Tier 7 Files List ---")
for idx, f7 in enumerate(tier7_files, 1):
    print(f"{idx:2d}. {f7['path']} (size={f7['size']} bytes, sha256={f7['sha256'][:16]}...)")

with open('_appdata/forensics/step73_55c_inventory_validation.json', 'w', encoding='utf-8') as f:
    json.dump({
        'total_items': len(items),
        'unique_items': len(unique_paths),
        'live_untracked_count': len(current_untracked),
        'new_files_since_55a': sorted(list(missing_in_inventory)),
        'tier_distribution': {f"Tier {k}": v for k, v in sorted(tier_distribution.items())},
        'tier3_reconciliation': {
            'tier3_count': len(tier3_files),
            'explanation': '653 preliminary candidate files included root and diagnostic test scripts. Filtering scripts/ into Tier 1 leaves 320 pure application/frontend source files.'
        },
        'tier7_items_count': len(tier7_files),
        'tier7_items': tier7_files
    }, f, indent=2)

print("\nSaved inventory validation to _appdata/forensics/step73_55c_inventory_validation.json")
