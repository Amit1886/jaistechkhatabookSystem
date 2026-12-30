import os
import sys
import json
import subprocess
from pathlib import Path

REPO_ROOT = Path("C:/Users/hp/Pictures/gethub project/jaistechkhatabookSystem")
os.chdir(REPO_ROOT)

print("=== Task 5: Review & Classify 388 Tracked Modifications ===")

# Read tracked modified files from step73_55a
with open('_appdata/forensics/step73_55a_tracked_modified.json', 'r', encoding='utf-8') as f:
    tracked_data = json.load(f)

tracked_files = tracked_data['tracked_modified']
print(f"Total tracked modifications to classify: {len(tracked_files)}")

# 8 Functional Categories:
# 1. Application source
# 2. Security/authentication
# 3. Financial/ledger/banking
# 4. Database/migration/configuration
# 5. Frontend/UI
# 6. Test/diagnostic
# 7. Reports/evidence
# 8. Unknown

classified_tracked = []
category_counts = {
    'Application source': 0,
    'Security/authentication': 0,
    'Financial/ledger/banking': 0,
    'Database/migration/configuration': 0,
    'Frontend/UI': 0,
    'Test/diagnostic': 0,
    'Reports/evidence': 0,
    'Unknown': 0
}

high_risk_changes = []

for item in tracked_files:
    p = item['path']
    norm_p = p.replace('\\', '/')
    lower_p = norm_p.lower()
    status = item['status']
    
    cat = 'Unknown'
    risk = 'Low'
    risk_reason = ''
    
    # Check .env specifically
    if norm_p == '.env':
        cat = 'Security/authentication'
        risk = 'CRITICAL'
        risk_reason = 'Configuration file containing runtime keys and secrets. Must not be staged or exposed.'
    elif norm_p == '.env.example':
        cat = 'Database/migration/configuration'
        risk = 'Low'
    # Security/auth
    elif any(k in lower_p for k in ['otp', 'auth', 'security', 'permission', 'accounts/admin.py', 'accounts/models.py', 'accounts/otp_delivery.py', 'accounts/backends.py']):
        cat = 'Security/authentication'
        risk = 'Medium-High'
        risk_reason = 'Affects authentication, OTP masking, or permission engine.'
    # Financial/ledger/banking
    elif any(k in lower_p for k in ['ledger', 'bank_import', 'banking', 'wallet', 'payment', 'expense', 'invoice', 'commerce/views.py', 'commerce/signals.py']):
        cat = 'Financial/ledger/banking'
        risk = 'HIGH'
        risk_reason = 'Affects double-entry ledger, bank reconciliation, payment processing, or wallet transactions.'
    # Frontend/UI
    elif norm_p.startswith('static/') or '/templates/' in norm_p or norm_p.endswith(('.html', '.css', '.js')):
        cat = 'Frontend/UI'
        risk = 'Low-Medium'
    # Test/diagnostic
    elif 'test' in lower_p or lower_p.startswith('scripts/'):
        cat = 'Test/diagnostic'
        risk = 'Low'
    # Reports/evidence
    elif lower_p.endswith('.md') or 'report' in lower_p:
        cat = 'Reports/evidence'
        risk = 'Low'
    # Database/migration/configuration
    elif 'settings' in lower_p or 'migrations' in lower_p or norm_p.endswith(('.json', '.yaml', '.yml', '.toml')):
        cat = 'Database/migration/configuration'
        risk = 'Medium'
    # General app source
    elif norm_p.endswith('.py'):
        cat = 'Application source'
        risk = 'Medium'
    else:
        cat = 'Unknown'

    category_counts[cat] += 1
    if risk in ['CRITICAL', 'HIGH', 'Medium-High']:
        high_risk_changes.append({
            'path': norm_p,
            'category': cat,
            'risk': risk,
            'reason': risk_reason
        })
        
    classified_tracked.append({
        'path': norm_p,
        'git_status': status,
        'category': cat,
        'risk_level': risk,
        'risk_reason': risk_reason
    })

print("\n--- Tracked Modifications Classification Breakdown ---")
for k, v in category_counts.items():
    print(f"  {k}: {v} files")

print(f"\nTotal High-Risk changes detected: {len(high_risk_changes)}")

with open('_appdata/forensics/step73_55b_tracked_modifications_classified.json', 'w', encoding='utf-8') as f:
    json.dump({
        'total_tracked_modifications': len(classified_tracked),
        'category_counts': category_counts,
        'high_risk_count': len(high_risk_changes),
        'high_risk_changes': high_risk_changes,
        'files': classified_tracked
    }, f, indent=2)

print("Saved classified tracked modifications to _appdata/forensics/step73_55b_tracked_modifications_classified.json")
