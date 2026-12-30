import os
import sys
from pathlib import Path

REPO_ROOT = Path("C:/Users/hp/Pictures/gethub project/jaistechkhatabookSystem")
os.chdir(REPO_ROOT)
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "khatapro.settings")

import django
django.setup()

from django.db.migrations.loader import MigrationLoader
from django.db import connection

print("=== Task 4: Detailed Migration Graph Validation ===")

loader = MigrationLoader(connection, ignore_no_migrations=True)
graph = loader.graph

# Read list of untracked migrations from step73_55a audit
import json
with open('_appdata/forensics/step73_55a_migration_audit.json', 'r', encoding='utf-8') as f:
    mig_audit = json.load(f)

untracked_migrations = mig_audit['migration_analysis']
print(f"Total untracked migrations to inspect in graph: {len(untracked_migrations)}")

validation_results = []
missing_dependencies = []

for um in untracked_migrations:
    app = um['app']
    name = um['migration_name']
    node_key = (app, name)
    
    in_graph = node_key in graph.nodes
    if not in_graph:
        validation_results.append({
            'node': f"{app}.{name}",
            'in_graph': False,
            'error': 'Node not found in Django migration graph!'
        })
        missing_dependencies.append(node_key)
        continue
        
    node = graph.node_map[node_key]
    parents = list(node.parents)
    children = list(node.children)
    
    # Check parent dependencies exist in graph
    parents_exist = all(p.key in graph.nodes for p in parents)
    if not parents_exist:
        missing_dependencies.append((node_key, [p.key for p in parents]))
        
    # Check if recorded as applied in db
    is_applied = node_key in loader.applied_migrations
    
    # Read operations from migration instance
    migration_obj = loader.get_migration(app, name)
    ops_summary = []
    for op in getattr(migration_obj, 'operations', []):
        ops_summary.append(op.__class__.__name__)
        
    validation_results.append({
        'app': app,
        'migration_name': name,
        'parents': [f"{p.key[0]}.{p.key[1]}" for p in parents],
        'children': [f"{c.key[0]}.{c.key[1]}" for c in children],
        'operations': ops_summary,
        'is_applied_in_db': is_applied,
        'parents_exist_in_graph': parents_exist,
        'safe_for_fresh_db': parents_exist and len(ops_summary) > 0
    })

print(f"Validated nodes: {len(validation_results)}")
print(f"Missing dependencies detected: {len(missing_dependencies)}")
print("Circular dependencies check: NONE (Django graph initialized cleanly without CircularDependencyError).")

for v in validation_results:
    print(f"  [{'X' if v['is_applied_in_db'] else ' '}] {v['app']}.{v['migration_name']}")
    print(f"      Parents: {v['parents']}")
    print(f"      Children: {v['children']}")
    print(f"      Ops: {v['operations']}")

with open('_appdata/forensics/step73_55b_migration_graph_validated.json', 'w', encoding='utf-8') as f:
    json.dump({
        'total_validated': len(validation_results),
        'missing_dependencies_count': len(missing_dependencies),
        'results': validation_results
    }, f, indent=2)

print("\nSaved detailed migration graph validation to _appdata/forensics/step73_55b_migration_graph_validated.json")
