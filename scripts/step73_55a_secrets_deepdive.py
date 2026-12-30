import os
import json
import re
from pathlib import Path

REPO_ROOT = Path("C:/Users/hp/Pictures/gethub project/jaistechkhatabookSystem")
os.chdir(REPO_ROOT)

with open('_appdata/forensics/step73_55a_complete_untracked_inventory.json', 'r', encoding='utf-8') as f:
    inv = json.load(f)

# Group sensitive findings
categories = {
    'whatsapp_gateway_tokens': [],
    'gateway_key_usage': [],
    'env_and_config': [],
    'db_backups_and_exports': [],
    'auth_and_keys': [],
    'other_sensitive_matches': []
}

for item in inv['items']:
    p = item['path']
    lower_p = p.lower()
    
    if 'whatsapp_gateway/tokens' in lower_p:
        categories['whatsapp_gateway_tokens'].append(item)
    elif 'gateway_key_usage' in lower_p:
        categories['gateway_key_usage'].append(item)
    elif lower_p.endswith('.env') or 'env' in lower_p.split('/'):
        categories['env_and_config'].append(item)
    elif 'backup' in lower_p or lower_p.endswith(('.sqlite3', '.sql', '.dump')):
        categories['db_backups_and_exports'].append(item)
    elif any(k in lower_p for k in ['id_rsa', 'private', 'secret', 'token', 'credential']):
        categories['auth_and_keys'].append(item)
    elif item['is_sensitive']:
        categories['other_sensitive_matches'].append(item)

print("Sensitive Categories Summary:")
for k, v in categories.items():
    print(f"  {k}: {len(v)} files")

# Detailed check of whatsapp_gateway/tokens/
print("\n--- WhatsApp Gateway Tokens Sample ---")
for x in categories['whatsapp_gateway_tokens'][:5]:
    print(f"  {x['path']} (size={x['size']} bytes, sha256={x['sha256'][:16]}...)")

# Detailed check of gateway_key_usage.txt
print("\n--- Gateway Key Usage Files ---")
for x in categories['gateway_key_usage']:
    print(f"  {x['path']} (size={x['size']} bytes)")

# Check .env and env related
print("\n--- Env and Config Files ---")
for x in categories['env_and_config']:
    print(f"  {x['path']} (size={x['size']} bytes)")

with open('_appdata/forensics/step73_55a_secrets_audit.json', 'w', encoding='utf-8') as f:
    json.dump({
        'categories_count': {k: len(v) for k, v in categories.items()},
        'categories': categories
    }, f, indent=2)

print("\nSaved detailed secrets audit to _appdata/forensics/step73_55a_secrets_audit.json")
