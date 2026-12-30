import os
import json
from pathlib import Path

REPO_ROOT = Path("C:/Users/hp/Pictures/gethub project/jaistechkhatabookSystem")
os.chdir(REPO_ROOT)

print("=== Task 6: Comprehensive File-Level Governance Decision Plan ===")

with open('_appdata/forensics/step73_55b_reconciled_inventory.json', 'r', encoding='utf-8') as f:
    rec_inv = json.load(f)

items = rec_inv['items']

governance_buckets = {
    'remain_untracked': [],
    'add_to_gitignore': [],
    'eligible_for_version_control': [],
    'migrations_preserve_and_review': [],
    'sensitive_protect': [],
    'unknown_requires_approval': []
}

for item in items:
    tier = item['primary_governance_tier']
    p = item['path']
    
    if tier == 1 or tier == 5:
        # Tier 1: Local diagnostic scripts; Tier 5: Historical reports and browser evidence
        governance_buckets['remain_untracked'].append({
            'path': p,
            'tier': tier,
            'reason': item['tier_assignment_reason']
        })
    elif tier == 2:
        governance_buckets['add_to_gitignore'].append({
            'path': p,
            'reason': 'Generated build cache, OS stream relic, or redirected test output'
        })
    elif tier == 3:
        governance_buckets['eligible_for_version_control'].append({
            'path': p,
            'reason': 'Active backend/frontend application source, template, or configuration'
        })
    elif tier == 4:
        governance_buckets['migrations_preserve_and_review'].append({
            'path': p,
            'reason': 'Active applied schema migration recorded in db.sqlite3'
        })
    elif tier == 6:
        governance_buckets['sensitive_protect'].append({
            'path': p,
            'reason': 'Runtime session token, credential key log, or operational backup'
        })
    elif tier == 7:
        governance_buckets['unknown_requires_approval'].append({
            'path': p,
            'reason': 'Ambiguous root or unclassified artifact awaiting developer sign-off'
        })

print("Governance Buckets Breakdown:")
for k, v in governance_buckets.items():
    print(f"  {k}: {len(v)} files")

# Verification that sum equals 2,968
total_bucketed = sum(len(v) for v in governance_buckets.values())
print(f"Total bucketed: {total_bucketed} (Exact match to 2968: {total_bucketed == 2968})")

with open('_appdata/forensics/step73_55b_governance_decision_plan.json', 'w', encoding='utf-8') as f:
    json.dump({
        'total_untracked_files': total_bucketed,
        'summary': {k: len(v) for k, v in governance_buckets.items()},
        'buckets': governance_buckets
    }, f, indent=2)

print("Saved file-level governance decision plan to _appdata/forensics/step73_55b_governance_decision_plan.json")
