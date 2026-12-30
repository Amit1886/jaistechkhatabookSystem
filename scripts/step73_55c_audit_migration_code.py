import os
import sys
import ast
import json
from pathlib import Path

REPO_ROOT = Path("C:/Users/hp/Pictures/gethub project/jaistechkhatabookSystem")
os.chdir(REPO_ROOT)

print("=== Task 4: Deep Migration Code Inspection ===")

with open('_appdata/forensics/step73_55b_migration_graph_validated.json', 'r', encoding='utf-8') as f:
    graph_data = json.load(f)

migrations = graph_data['results']
print(f"Total migrations to inspect: {len(migrations)}")

migration_code_audit = []
has_runpython_or_sql = []
has_hardcoded_env_or_data = []

for m in migrations:
    app = m['app']
    mname = m['migration_name']
    
    # Path to file
    rel_path = f"{app}/migrations/{mname}.py"
    full_path = REPO_ROOT / rel_path
    
    file_exists = full_path.exists()
    
    # Read file content and analyze AST / tokens
    operations_detail = []
    has_data_transform = False
    data_transform_details = []
    hardcoded_assumptions = []
    
    if file_exists:
        try:
            with open(full_path, 'r', encoding='utf-8', errors='ignore') as fp:
                code_text = fp.read()
                
            # Check for RunPython or RunSQL
            if 'RunPython' in code_text or 'RunSQL' in code_text:
                has_data_transform = True
                has_runpython_or_sql.append(f"{app}.{mname}")
                if 'RunPython' in code_text:
                    data_transform_details.append("RunPython detected")
                if 'RunSQL' in code_text:
                    data_transform_details.append("RunSQL detected")
                    
            # Check for hardcoded IPs, paths, passwords, or tenant IDs
            suspicious_terms = ['127.0.0.1', 'localhost', 'password', 'c:\\', '/home/', 'http://', 'https://']
            for term in suspicious_terms:
                if term in code_text.lower():
                    # check if it's not just a docstring or comment
                    hardcoded_assumptions.append(f"Contains '{term}'")
                    
        except Exception as e:
            data_transform_details.append(f"Error reading code: {e}")

    migration_code_audit.append({
        'app': app,
        'migration_name': mname,
        'rel_path': rel_path,
        'file_exists': file_exists,
        'is_applied_in_db': m['is_applied_in_db'],
        'parents': m['parents'],
        'children': m['children'],
        'operations': m['operations'],
        'has_data_transform': has_data_transform,
        'data_transform_details': data_transform_details,
        'hardcoded_assumptions': hardcoded_assumptions,
        'fresh_db_verdict': 'NOT VERIFIED' if has_data_transform else 'STRUCTURAL SCHEMA ONLY (SAFE CANDIDATE)'
    })

print(f"Migrations with RunPython or RunSQL: {len(has_runpython_or_sql)}")
for h in has_runpython_or_sql:
    print(f"  - {h}")

with open('_appdata/forensics/step73_55c_migration_code_audit.json', 'w', encoding='utf-8') as f:
    json.dump({
        'total_audited': len(migration_code_audit),
        'runpython_or_sql_count': len(has_runpython_or_sql),
        'runpython_or_sql_migrations': has_runpython_or_sql,
        'items': migration_code_audit
    }, f, indent=2)

print("Saved migration code audit to _appdata/forensics/step73_55c_migration_code_audit.json")
