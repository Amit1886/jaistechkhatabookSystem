import os
import json
from pathlib import Path

REPO_ROOT = Path("C:/Users/hp/Pictures/gethub project/jaistechkhatabookSystem")
os.chdir(REPO_ROOT)

with open('_appdata/forensics/step73_55a_complete_untracked_inventory.json', 'r', encoding='utf-8') as f:
    inv = json.load(f)

# The 7 Plan Categories:
# 1. Files that should remain untracked (e.g. historical diagnostic scripts, scratch verification tools)
# 2. Files that should be added to .gitignore (e.g. caches, temporary test stdout/stderr, nul, dart_tool, tokens)
# 3. Application source files that should eventually be version-controlled (templates, views, services, static CSS/JS)
# 4. Migration files that require preservation and review (38 active migrations)
# 5. Historical reports and evidence that must be retained (Markdown reports, browser screenshots)
# 6. Sensitive files that must never be committed (whatsapp_gateway tokens, gateway_key_usage.txt, potential credentials)
# 7. Unknown items requiring human approval (unclassified/ambiguous files)

plan = {
    '1_remain_untracked_tools': [],
    '2_add_to_gitignore': [],
    '3_app_source_to_version_control': [],
    '4_migrations_preserve_and_review': [],
    '5_historical_reports_and_evidence': [],
    '6_sensitive_never_commit': [],
    '7_unknown_requires_approval': []
}

for item in inv['items']:
    p = item['path']
    cls = item['classification']
    lower_p = p.lower()
    
    # Category 6: Sensitive files that must never be committed
    if 'whatsapp_gateway/tokens' in lower_p or 'gateway_key_usage' in lower_p or lower_p.endswith('.env') or 'credential' in lower_p:
        plan['6_sensitive_never_commit'].append(item)
    # Category 4: Migration files
    elif cls == 'Django migrations':
        plan['4_migrations_preserve_and_review'].append(item)
    # Category 5: Historical reports and evidence
    elif cls in ['Historical reports', 'Browser evidence and screenshots'] or lower_p.startswith(('step', 'visual_pdf_qa', 'test_screenshots')):
        plan['5_historical_reports_and_evidence'].append(item)
    # Category 2: Files that should be added to .gitignore
    elif p == 'nul' or '/.dart_tool/' in p or p.startswith('flutter_app/.dart_tool/') or p in ['test_err.txt', 'test_out.txt', 'test_results_p56.txt', 'test_hub_results.txt'] or cls == 'Generated caches and temporary artifacts':
        plan['2_add_to_gitignore'].append(item)
    # Category 3: Application source files that should eventually be version-controlled
    elif cls in ['Application source code', 'Frontend source code', 'Security and authentication files', 'Configuration files']:
        plan['3_app_source_to_version_control'].append(item)
    # Category 1: Diagnostic / inspection scripts to remain untracked / maintain in scripts
    elif cls in ['Database inspection scripts', 'Tests and test utilities'] or lower_p.startswith('scripts/'):
        plan['1_remain_untracked_tools'].append(item)
    # Category 7: Unknown / requires human approval
    else:
        plan['7_unknown_requires_approval'].append(item)

print("Plan Breakdown:")
for k, v in plan.items():
    print(f"  {k}: {len(v)} files")

with open('_appdata/forensics/step73_55a_preservation_plan.json', 'w', encoding='utf-8') as f:
    json.dump({
        'summary': {k: len(v) for k, v in plan.items()},
        'plan': plan
    }, f, indent=2)

print("Saved preservation plan to _appdata/forensics/step73_55a_preservation_plan.json")
