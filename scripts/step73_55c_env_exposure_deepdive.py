import os
import sys
import subprocess
from pathlib import Path

REPO_ROOT = Path("C:/Users/hp/Pictures/gethub project/jaistechkhatabookSystem")
os.chdir(REPO_ROOT)

print("=== Task 2: Historical .env Security Exposure Deep-Dive ===")

# Commits to inspect: 6eaa0e2e, 8128418c, 5a66ac77
target_commits = ['6eaa0e2e', '8128418c', '5a66ac77']

commit_inspection = []

for c in target_commits:
    # 1. Is commit reachable from HEAD?
    proc_reach = subprocess.run(['git', 'merge-base', '--is-ancestor', c, 'HEAD'], capture_output=True)
    is_ancestor = (proc_reach.returncode == 0)
    
    # 2. Check if .env was present in this commit
    proc_show_env = subprocess.run(['git', 'show', f"{c}:.env"], capture_output=True, text=True, errors='replace')
    env_present = (proc_show_env.returncode == 0)
    
    # 3. Extract keys present in .env without printing values
    keys_in_env = []
    if env_present:
        for line in proc_show_env.stdout.splitlines():
            line = line.strip()
            if line and not line.startswith('#') and '=' in line:
                k = line.split('=', 1)[0].strip()
                keys_in_env.append(k)
                
    commit_inspection.append({
        'commit_id': c,
        'is_ancestor_of_head': is_ancestor,
        'env_present': env_present,
        'key_count': len(keys_in_env),
        'keys': sorted(list(set(keys_in_env)))
    })

print("Historical Commit Inspection Results:")
for ci in commit_inspection:
    print(f"Commit {ci['commit_id']}: Reachable={ci['is_ancestor_of_head']}, .env present={ci['env_present']}, keys count={ci['key_count']}")
    print(f"  Key names sample: {ci['keys'][:8]}...")

# 4. Check git remote tracking and pushed commits
proc_branch_r = subprocess.run(['git', 'branch', '-r'], capture_output=True, text=True)
remote_branches = proc_branch_r.stdout.strip()
print("\nRemote branches:")
print(remote_branches if remote_branches else "No remote tracking branches found.")

# Check if origin/phase2-design-production or similar exists
proc_remote_head = subprocess.run(['git', 'rev-parse', '--verify', 'origin/phase2-design-production'], capture_output=True, text=True)
print("origin/phase2-design-production:", proc_remote_head.stdout.strip() if proc_remote_head.returncode == 0 else "Does not exist locally")

# Check which commits from HEAD are already on origin
proc_unpushed = subprocess.run(['git', 'log', 'origin/master..HEAD', '--oneline'], capture_output=True, text=True)
# Or check git status
proc_status_b = subprocess.run(['git', 'status', '-sb'], capture_output=True, text=True)
print("git status -sb:", proc_status_b.stdout.strip())

# Check if target commits are in origin/master or any remote branch
for c in target_commits:
    proc_in_origin = subprocess.run(['git', 'branch', '-r', '--contains', c], capture_output=True, text=True)
    print(f"Commit {c} in remote branches: {proc_in_origin.stdout.strip() if proc_in_origin.stdout.strip() else 'NONE (Local only or remote branch uncontained)'}")

# 5. Check current working tree .env newly introduced keys
proc_diff_env = subprocess.run(['git', 'diff', 'HEAD', '--', '.env'], capture_output=True, text=True)
diff_additions = []
for line in proc_diff_env.stdout.splitlines():
    if line.startswith('+') and not line.startswith('+++'):
        trimmed = line[1:].strip()
        if trimmed and not trimmed.startswith('#') and '=' in trimmed:
            diff_additions.append(trimmed.split('=', 1)[0].strip())

print(f"\nNewly introduced keys in current working-tree .env: {sorted(list(set(diff_additions)))}")

# 6. Credential Rotation Matrix
rotation_matrix = [
    {
        'category': 'Payment Gateway (Razorpay)',
        'keys': ['RAZORPAY_KEY_ID', 'RAZORPAY_KEY_SECRET', 'RAZORPAY_WEBHOOK_SECRET'],
        'historical_exposure': 'ESTABLISHED (Keys were committed in 5a66ac77)',
        'current_validity': 'LIVE / STAGING TEST CREDENTIALS',
        'rotation_policy': 'ROTATION REQUIRED BEFORE ANY REMOTE PUSH OR PRODUCTION CUTOVER',
        'responsible_environment': 'Production / Razorpay Merchant Dashboard'
    },
    {
        'category': 'Messaging Gateway (WhatsApp / WA_GATEWAY)',
        'keys': ['GATEWAY_API_KEY', 'WA_GATEWAY_API_KEY', 'WA_GATEWAY_BASE_URL'],
        'historical_exposure': 'ESTABLISHED (Keys were committed in 5a66ac77)',
        'current_validity': 'LOCAL / STAGING SERVICE TOKEN',
        'rotation_policy': 'ROTATION REQUIRED BEFORE PRODUCTION RELEASE',
        'responsible_environment': 'Production / WhatsApp Gateway Instance'
    },
    {
        'category': 'AI Services (OpenAI)',
        'keys': ['OPENAI_API_KEY'],
        'historical_exposure': 'ESTABLISHED (Key format present in 5a66ac77)',
        'current_validity': 'API KEY',
        'rotation_policy': 'ROTATION REQUIRED BEFORE PUBLIC REPOSITORY EXPOSURE',
        'responsible_environment': 'Production / OpenAI Organization Dashboard'
    },
    {
        'category': 'Django Platform Security',
        'keys': ['DJANGO_SECRET_KEY', 'SECRET_KEY'],
        'historical_exposure': 'ESTABLISHED (Committed in 6eaa0e2e & 5a66ac77)',
        'current_validity': 'KNOWN / INSECURE IN REPO HISTORY',
        'rotation_policy': 'ROTATION MANDATORY (Must be dynamically injected via environment variables in production)',
        'responsible_environment': 'Production Infrastructure / Docker / Kubernetes Secrets'
    },
    {
        'category': 'Logistics Gateway (Shiprocket)',
        'keys': ['SHIPROCKET_SANDBOX_ALLOWED_HOSTS'],
        'historical_exposure': 'NON-SECRET (Configuration host filter)',
        'current_validity': 'VALID',
        'rotation_policy': 'NO ROTATION REQUIRED (Non-credential config)',
        'responsible_environment': 'Application Configuration'
    }
]

import json
with open('_appdata/forensics/step73_55c_env_security_audit.json', 'w', encoding='utf-8') as f:
    json.dump({
        'target_commits': commit_inspection,
        'remote_status': {
            'status_sb': proc_status_b.stdout.strip(),
            'remote_branches': remote_branches
        },
        'newly_introduced_keys': sorted(list(set(diff_additions))),
        'credential_rotation_matrix': rotation_matrix
    }, f, indent=2)

print("\nSaved .env security audit to _appdata/forensics/step73_55c_env_security_audit.json")
