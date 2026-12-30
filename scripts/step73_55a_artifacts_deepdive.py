import os
import json
from pathlib import Path

REPO_ROOT = Path("C:/Users/hp/Pictures/gethub project/jaistechkhatabookSystem")
os.chdir(REPO_ROOT)

with open('_appdata/forensics/step73_55a_complete_untracked_inventory.json', 'r', encoding='utf-8') as f:
    inv = json.load(f)

# Inspect generated artifacts, evidence directories, test outputs, etc.
generated_patterns = {
    'nul_file': [],
    'dart_tool': [],
    'test_outputs_and_err': [],
    'browser_evidence_dirs': {},
    'diagnostic_text_outputs': [],
    'visual_pdf_qa': [],
    'test_screenshots': [],
    'static_fonts': [],
    'other_artifacts': []
}

for item in inv['items']:
    p = item['path']
    lower_p = p.lower()
    
    if p == 'nul':
        generated_patterns['nul_file'].append(item)
    elif '/.dart_tool/' in p or p.startswith('flutter_app/.dart_tool/'):
        generated_patterns['dart_tool'].append(item)
    elif p in ['test_err.txt', 'test_out.txt', 'test_results_p56.txt', 'test_hub_results.txt', 'test_chains_quick.py', 'test_dashboard.py']:
        generated_patterns['test_outputs_and_err'].append(item)
    elif 'browser_evidence' in lower_p:
        # group by top folder e.g. step73_50_browser_evidence
        folder = p.split('/')[0]
        generated_patterns['browser_evidence_dirs'].setdefault(folder, []).append(item)
    elif lower_p.startswith('test_screenshots'):
        generated_patterns['test_screenshots'].append(item)
    elif lower_p.startswith('visual_pdf_qa'):
        generated_patterns['visual_pdf_qa'].append(item)
    elif lower_p.startswith('static/fonts'):
        generated_patterns['static_fonts'].append(item)
    elif lower_p.endswith('.txt') and ('audit' in lower_p or 'target' in lower_p):
        generated_patterns['diagnostic_text_outputs'].append(item)

print(f"nul file found: {len(generated_patterns['nul_file'])}")
print(f"dart_tool entries: {len(generated_patterns['dart_tool'])}")
print(f"test_outputs_and_err: {len(generated_patterns['test_outputs_and_err'])}")
print(f"browser evidence folder count: {len(generated_patterns['browser_evidence_dirs'])}")
total_evidence_files = sum(len(v) for v in generated_patterns['browser_evidence_dirs'].values())
print(f"browser evidence total files: {total_evidence_files}")
print(f"test_screenshots: {len(generated_patterns['test_screenshots'])}")
print(f"visual_pdf_qa: {len(generated_patterns['visual_pdf_qa'])}")
print(f"static/fonts: {len(generated_patterns['static_fonts'])}")

with open('_appdata/forensics/step73_55a_generated_artifacts.json', 'w', encoding='utf-8') as f:
    json.dump({
        'nul_file_count': len(generated_patterns['nul_file']),
        'dart_tool_count': len(generated_patterns['dart_tool']),
        'test_outputs_and_err_count': len(generated_patterns['test_outputs_and_err']),
        'browser_evidence_dirs_count': len(generated_patterns['browser_evidence_dirs']),
        'browser_evidence_files_total': total_evidence_files,
        'test_screenshots_count': len(generated_patterns['test_screenshots']),
        'visual_pdf_qa_count': len(generated_patterns['visual_pdf_qa']),
        'static_fonts_count': len(generated_patterns['static_fonts']),
        'browser_evidence_summary': {k: len(v) for k, v in sorted(generated_patterns['browser_evidence_dirs'].items())}
    }, f, indent=2)

print("Saved generated artifacts analysis to _appdata/forensics/step73_55a_generated_artifacts.json")
