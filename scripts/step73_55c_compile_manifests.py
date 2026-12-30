import os
import sys
import json
from pathlib import Path

REPO_ROOT = Path("C:/Users/hp/Pictures/gethub project/jaistechkhatabookSystem")
os.chdir(REPO_ROOT)

print("=== Task 5: Compile Controlled Release Manifests A, B, C ===")

# Read reconciled inventory
with open('_appdata/forensics/step73_55b_reconciled_inventory.json', 'r', encoding='utf-8') as f:
    rec_data = json.load(f)
items = rec_data['items']

# Manifest A: Security Protection Manifest
# Paths to strictly exclude / protect from committing
manifest_a_items = []

# 1. .env
manifest_a_items.append({
    'path': '.env',
    'nature': 'Tracked configuration containing active credentials',
    'protection_strategy': 'Never stage in feature branches. Inject via container env vars in production. Coordinate historical untracking commit.'
})

# 2. whatsapp_gateway/tokens/
manifest_a_items.append({
    'path': 'whatsapp_gateway/tokens/',
    'nature': '734 browser profile cache / session token files',
    'protection_strategy': 'Add to .gitignore. Strictly untracked.'
})

# 3. gateway_key_usage.txt
manifest_a_items.append({
    'path': 'gateway_key_usage.txt',
    'nature': 'Gateway API usage log',
    'protection_strategy': 'Add to .gitignore or relocate to _appdata/.'
})

# 4. _appdata/backups/
manifest_a_items.append({
    'path': '_appdata/backups/',
    'nature': 'Operational SQLite database backups (99 snapshots on disk)',
    'protection_strategy': 'Preserved on disk. Ignored via .gitignore pattern _appdata/.'
})

# Manifest B: Migration Release Manifest (All 38 migration files in topological order)
with open('_appdata/forensics/step73_55c_migration_code_audit.json', 'r', encoding='utf-8') as f:
    mig_code = json.load(f)

# Sort migrations topologically based on parents
manifest_b_items = []
for m in mig_code['items']:
    manifest_b_items.append({
        'app': m['app'],
        'migration_name': m['migration_name'],
        'rel_path': m['rel_path'],
        'parents': m['parents'],
        'children': m['children'],
        'operations': m['operations'],
        'has_data_transform': m['has_data_transform'],
        'data_transform_details': m['data_transform_details'],
        'requires_manual_review': m['has_data_transform']
    })

# Manifest C: Source Integration Manifest (All 320 Tier 3 files)
tier3_items = [it for it in items if it['primary_governance_tier'] == 3]

manifest_c_items = []
domain_counts = {}

for it in tier3_items:
    p = it['path']
    # identify app / domain
    parts = p.split('/')
    if p.startswith('templates/'):
        domain = f"templates/{parts[1]}"
    elif p.startswith('static/'):
        domain = f"static/{parts[1]}"
    else:
        domain = parts[0]
        
    domain_counts[domain] = domain_counts.get(domain, 0) + 1
    
    # Risk rating
    risk = 'Low'
    if any(k in p.lower() for k in ['permission', 'auth', 'payment', 'ledger', 'bank', 'wallet']):
        risk = 'Medium-High'
    elif p.endswith('.py'):
        risk = 'Medium'
        
    manifest_c_items.append({
        'path': p,
        'domain': domain,
        'size': it['size'],
        'sha256': it['sha256'],
        'risk_rating': risk,
        'recommended_integration_batch': f"Batch_{domain.replace('/', '_')}"
    })

print(f"Manifest A items: {len(manifest_a_items)}")
print(f"Manifest B items: {len(manifest_b_items)}")
print(f"Manifest C items: {len(manifest_c_items)}")
print("\nManifest C domain distribution:")
for d, c in sorted(domain_counts.items(), key=lambda x: -x[1]):
    print(f"  {d}: {c} files")

with open('_appdata/forensics/step73_55c_controlled_release_manifests.json', 'w', encoding='utf-8') as f:
    json.dump({
        'manifest_a_security_protection': manifest_a_items,
        'manifest_b_migration_release': manifest_b_items,
        'manifest_c_source_integration': {
            'total_files': len(manifest_c_items),
            'domain_distribution': domain_counts,
            'files': manifest_c_items
        }
    }, f, indent=2)

print("\nSaved controlled release manifests to _appdata/forensics/step73_55c_controlled_release_manifests.json")
