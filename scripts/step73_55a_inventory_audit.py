import os
import sys
import json
import hashlib
import datetime
import re
from pathlib import Path

REPO_ROOT = Path("C:/Users/hp/Pictures/gethub project/jaistechkhatabookSystem")
os.chdir(REPO_ROOT)

def compute_sha256(filepath):
    h = hashlib.sha256()
    try:
        with open(filepath, 'rb') as f:
            while chunk := f.read(65536):
                h.update(chunk)
        return h.hexdigest()
    except Exception as e:
        return f"ERROR: {str(e)}"

# Read git status -uall untracked list from status script
with open('_appdata/forensics/step73_55a_tracked_modified.json', 'r', encoding='utf-8') as f:
    tracked_meta = json.load(f)

# Re-run git status -uall to get the exact raw untracked lines
import subprocess
proc = subprocess.run(
    ['git', 'status', '--porcelain=v1', '-uall'],
    stdout=subprocess.PIPE,
    stderr=subprocess.PIPE,
    text=True,
    encoding='utf-8',
    errors='replace'
)

untracked_paths = []
for line in proc.stdout.splitlines():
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
        untracked_paths.append(rel_path)

print(f"Total untracked files to inspect: {len(untracked_paths)}")

# Determine directories
untracked_dirs = set()
for p in untracked_paths:
    parent = str(Path(p).parent)
    while parent and parent != '.':
        untracked_dirs.add(parent.replace('\\', '/'))
        parent = str(Path(parent).parent)

print(f"Total unique untracked parent directories: {len(untracked_dirs)}")

# Secret patterns for scanning
SECRET_PATTERNS = [
    re.compile(r'api[_-]?key\s*[:=]\s*["\']?([a-zA-Z0-9_\-]{8,})["\']?', re.IGNORECASE),
    re.compile(r'secret[_-]?key\s*[:=]\s*["\']?([a-zA-Z0-9_\-]{8,})["\']?', re.IGNORECASE),
    re.compile(r'token\s*[:=]\s*["\']?([a-zA-Z0-9_\-]{8,})["\']?', re.IGNORECASE),
    re.compile(r'password\s*[:=]\s*["\']?([^\s"\']{6,})["\']?', re.IGNORECASE),
    re.compile(r'webhook[_-]?secret\s*[:=]\s*["\']?([a-zA-Z0-9_\-]{8,})["\']?', re.IGNORECASE),
    re.compile(r'private[_-]?key', re.IGNORECASE),
    re.compile(r'BEGIN (?:RSA|OPENSSH|DSA|EC|PGP)? PRIVATE KEY', re.IGNORECASE),
]

def mask_secret(val):
    if not val:
        return ""
    if len(val) <= 6:
        return "***"
    return f"{val[:3]}...{val[-3:]} (len={len(val)})"

def classify_path(p):
    norm_p = p.replace('\\', '/')
    lower_p = norm_p.lower()

    # 1. Potential secrets or credentials
    if 'token' in lower_p or 'secret' in lower_p or lower_p.endswith('.env') or 'gateway_key' in lower_p or 'credentials' in lower_p or 'id_rsa' in lower_p:
        return 'Potential secrets or credentials'

    # 2. Django migrations
    if '/migrations/' in norm_p and norm_p.endswith('.py') and not norm_p.endswith('__init__.py'):
        return 'Django migrations'

    # 3. Tests and test utilities
    if lower_p.startswith('tests/') or lower_p.startswith('scripts/test') or 'test_' in lower_p or '_test.py' in lower_p or '/tests/' in lower_p:
        return 'Tests and test utilities'

    # 4. Security and authentication files
    if 'otp' in lower_p or 'auth' in lower_p or 'security' in lower_p or 'permission' in lower_p:
        if norm_p.endswith(('.py', '.js', '.sh', '.json')):
            return 'Security and authentication files'

    # 5. Database inspection scripts
    if lower_p.startswith('scripts/') and ('verify' in lower_p or 'inspect' in lower_p or 'forensic' in lower_p or 'audit' in lower_p or 'check' in lower_p or 'db' in lower_p):
        return 'Database inspection scripts'

    # 6. Historical reports
    if lower_p.endswith(('.md', '.txt', '.log')) and ('report' in lower_p or 'step' in lower_p or 'acceptance' in lower_p or 'audit' in lower_p or 'billentra' in lower_p):
        return 'Historical reports'

    # 7. Browser evidence and screenshots
    if lower_p.endswith(('.png', '.jpg', '.jpeg', '.webp', '.webm', '.pdf')) or 'evidence' in lower_p or 'screenshot' in lower_p:
        return 'Browser evidence and screenshots'

    # 8. Generated caches and temporary artifacts
    if '/.dart_tool/' in norm_p or '/__pycache__/' in norm_p or norm_p.endswith(('.pyc', '.pyo', '.cache')) or lower_p == 'nul' or lower_p.startswith('tmp/') or lower_p.endswith('.tmp'):
        return 'Generated caches and temporary artifacts'

    # 9. Frontend source code
    if norm_p.startswith(('static/', 'frontend/', 'flutter_app/')) or norm_p.endswith(('.css', '.js', '.html', '.svg', '.woff', '.woff2', '.ttf', '.eot', '.dart')):
        if '/templates/' in norm_p or norm_p.startswith('templates/'):
            return 'Frontend source code'
        return 'Frontend source code'

    # 10. Application source code
    if norm_p.endswith('.py'):
        return 'Application source code'

    # 11. Configuration files
    if norm_p.endswith(('.json', '.yaml', '.yml', '.toml', '.ini', '.cfg', '.conf', '.properties', 'dockerfile')):
        return 'Configuration files'

    return 'Unknown / requires manual review'

inventory = []
classification_totals = {}
sensitive_findings = []

for idx, p in enumerate(untracked_paths):
    full_path = REPO_ROOT / p
    exists = full_path.exists()
    is_file = full_path.is_file() if exists else False
    size = full_path.stat().st_size if is_file else 0
    mtime = datetime.datetime.fromtimestamp(full_path.stat().st_mtime).isoformat() if exists else ""
    
    classification = classify_path(p)
    classification_totals[classification] = classification_totals.get(classification, 0) + 1
    
    # Compute sha256 for files under 20MB
    sha256 = ""
    if is_file:
        if size <= 20 * 1024 * 1024:
            sha256 = compute_sha256(full_path)
        else:
            sha256 = "SKIPPED_SIZE_LIMIT"
            
    # Check sensitivity
    is_sensitive = False
    sensitivity_reason = ""
    
    norm_p = p.replace('\\', '/')
    if classification == 'Potential secrets or credentials' or any(k in norm_p.lower() for k in ['token', 'secret', 'key', 'cred', '.env', 'password']):
        is_sensitive = True
        sensitivity_reason = "Path name matches secret/credential pattern"
        
    # Content scan for small text files
    if is_file and size < 512 * 1024:
        try:
            with open(full_path, 'r', encoding='utf-8', errors='ignore') as f:
                content = f.read()
                for pat in SECRET_PATTERNS:
                    match = pat.search(content)
                    if match:
                        is_sensitive = True
                        val = match.group(1) if match.groups() else match.group(0)
                        masked = mask_secret(val)
                        sensitivity_reason += f" [Content pattern match: {pat.pattern[:20]}... masked={masked}]"
        except Exception:
            pass

    if is_sensitive:
        sensitive_findings.append({
            'path': norm_p,
            'size': size,
            'mtime': mtime,
            'reason': sensitivity_reason
        })

    # Recommended action
    # 1: Add to .gitignore
    # 2: Version-control (application/frontend/migrations/test)
    # 3: Retain historical evidence untracked
    # 4: Exclude/protect secret
    # 5: Manual review
    rec_action = "Retain untracked (Audit evidence)"
    if classification == 'Potential secrets or credentials':
        rec_action = "Protect / Add to .gitignore / Never commit"
    elif classification == 'Generated caches and temporary artifacts':
        rec_action = "Add to .gitignore / Safe to ignore"
    elif classification in ['Application source code', 'Frontend source code', 'Django migrations', 'Tests and test utilities', 'Security and authentication files']:
        rec_action = "Preserve & Schedule for staged review / version control"
    elif classification in ['Historical reports', 'Browser evidence and screenshots']:
        rec_action = "Retain historical evidence untracked"
    elif classification == 'Database inspection scripts':
        rec_action = "Preserve diagnostic tool / Maintain in scripts/"
    elif classification == 'Unknown / requires manual review':
        rec_action = "Unknown / requires manual review"

    inventory.append({
        'path': norm_p,
        'is_file': is_file,
        'size': size,
        'mtime': mtime,
        'sha256': sha256,
        'classification': classification,
        'is_sensitive': is_sensitive,
        'recommended_action': rec_action
    })

# Write inventory to JSON
output_inv_path = REPO_ROOT / '_appdata/forensics/step73_55a_complete_untracked_inventory.json'
with open(output_inv_path, 'w', encoding='utf-8') as f:
    json.dump({
        'total_untracked_files': len(inventory),
        'total_untracked_dirs': len(untracked_dirs),
        'classification_totals': classification_totals,
        'sensitive_findings_count': len(sensitive_findings),
        'sensitive_findings': sensitive_findings,
        'items': inventory
    }, f, indent=2)

print(f"Inventory completed. Saved {len(inventory)} items to {output_inv_path}")
print("Classification breakdown:")
for k, v in sorted(classification_totals.items(), key=lambda x: -x[1]):
    print(f"  {k}: {v}")

print(f"Sensitive findings detected: {len(sensitive_findings)}")
