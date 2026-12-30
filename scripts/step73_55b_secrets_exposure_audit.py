import os
import sys
import subprocess
import hashlib
from pathlib import Path

REPO_ROOT = Path("C:/Users/hp/Pictures/gethub project/jaistechkhatabookSystem")
os.chdir(REPO_ROOT)

print("=== Task 3: Secret and Credential Exposure Deep-Dive ===")

# 1. Inspect .env and .env.example
# Does .env have git commit history?
proc_env_log = subprocess.run(['git', 'log', '--oneline', '-n', '5', '--', '.env'], capture_output=True, text=True)
print(".env commit history (last 5 commits touching .env):")
print(proc_env_log.stdout if proc_env_log.stdout else "No commit history found.")

# Hash of current .env and .env.example
for fname in ['.env', '.env.example']:
    if os.path.exists(fname):
        with open(fname, 'rb') as f:
            h = hashlib.sha256(f.read()).hexdigest()
            print(f"{fname} SHA256: {h}")

# Check diff summary of .env without printing secret values
proc_env_diff = subprocess.run(['git', 'diff', '--stat', '.env'], capture_output=True, text=True)
print(".env diff stat:", proc_env_diff.stdout.strip())

# Check diff keys modified in .env
proc_env_diff_full = subprocess.run(['git', 'diff', '.env'], capture_output=True, text=True)
diff_lines = proc_env_diff_full.stdout.splitlines()
modified_keys = []
for line in diff_lines:
    if line.startswith('+') and not line.startswith('+++'):
        key = line[1:].split('=')[0].strip()
        if key:
            modified_keys.append(key)
    elif line.startswith('-') and not line.startswith('---'):
        key = line[1:].split('=')[0].strip()
        if key:
            modified_keys.append(f"REMOVED:{key}")

print(f"Modified keys in .env (names only, no values): {sorted(list(set(modified_keys)))}")

# 2. Check if whatsapp_gateway/tokens/ has ever been committed
proc_wg_log = subprocess.run(['git', 'log', '--oneline', '-n', '5', '--', 'whatsapp_gateway/tokens'], capture_output=True, text=True)
print("\nwhatsapp_gateway/tokens/ commit history:")
print(proc_wg_log.stdout if proc_wg_log.stdout else "Zero commit history found in git tree (Strictly untracked).")

# 3. Check gateway_key_usage.txt git history
proc_gk_log = subprocess.run(['git', 'log', '--oneline', '-n', '5', '--', 'gateway_key_usage.txt'], capture_output=True, text=True)
print("\ngateway_key_usage.txt commit history:")
print(proc_gk_log.stdout if proc_gk_log.stdout else "Zero commit history found in git tree (Strictly untracked).")

# 4. Check whether any sensitive path is currently tracked
proc_tracked_sensitive = subprocess.run(['git', 'ls-files', 'whatsapp_gateway/tokens', 'gateway_key_usage.txt', '_appdata/backups'], capture_output=True, text=True)
print("\nTracked sensitive files check (ls-files):")
print(proc_tracked_sensitive.stdout if proc_tracked_sensitive.stdout else "None of these paths are tracked in Git index.")

# 5. Remote exposure check
proc_remotes = subprocess.run(['git', 'remote', '-v'], capture_output=True, text=True)
print("\nConfigured git remotes:")
print(proc_remotes.stdout if proc_remotes.stdout else "No remotes configured.")

print("\nTask 3 inspection complete.")
