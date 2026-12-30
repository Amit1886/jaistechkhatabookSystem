import os, glob, re, json

TEMPLATES_DIR = 'templates'
APPS_DIRS = glob.glob('*/templates/*') + glob.glob('apps/*/*/templates/*') + glob.glob('addons/*/templates/*')

all_html_files = []
for root, dirs, files in os.walk('.'):
    # Skip node_modules, .git, venv, brain
    if any(skip in root.lower() for skip in ['node_modules', '.git', 'venv', '.gemini', 'brain']):
        continue
    for f in files:
        if f.endswith('.html'):
            all_html_files.append(os.path.normpath(os.path.join(root, f)))

all_html_files = sorted(list(set(all_html_files)))
print(f"Total HTML templates found: {len(all_html_files)}")

# Analyze base templates and patterns
inventory = []
base_templates_count = {}

for path in all_html_files:
    try:
        with open(path, 'r', encoding='utf-8', errors='ignore') as fp:
            content = fp.read()
    except Exception:
        continue
        
    # Check extends
    extends_match = re.search(r'{%\s*extends\s*[\'"]([^\'"]+)[\'"]\s*%}', content)
    extends_val = extends_match.group(1) if extends_match else 'None (Root/Partial)'
    base_templates_count[extends_val] = base_templates_count.get(extends_val, 0) + 1
    
    # Check module
    parts = path.split(os.sep)
    module = parts[0] if parts[0] != 'templates' else (parts[1] if len(parts) > 2 else 'root_templates')
    
    # Check title
    title_match = re.search(r'{%\s*block\s+title\s*%}(.*?){%\s*endblock', content, re.DOTALL | re.IGNORECASE)
    page_title = title_match.group(1).strip() if title_match else ''
    
    # Check design system usage
    has_ds_page = 'ds-page' in content
    has_ds_card = 'ds-card' in content
    has_action_icon = 'action-icon-group' in content or 'action-icon-btn' in content
    has_table = '<table' in content
    has_form = '<form' in content
    has_dropdown = 'dropdown-menu' in content
    
    # Check for hardcoded styles
    inline_styles_count = len(re.findall(r'style\s*=\s*["\'][^"\']+["\']', content))
    
    inventory.append({
        'path': path.replace('\\', '/'),
        'module': module,
        'title': page_title,
        'extends': extends_val,
        'has_ds_page': has_ds_page,
        'has_ds_card': has_ds_card,
        'has_action_icon': has_action_icon,
        'has_table': has_table,
        'has_form': has_form,
        'has_dropdown': has_dropdown,
        'inline_styles': inline_styles_count
    })

print(f"\nTop 15 Extends Base Templates:")
for b, count in sorted(base_templates_count.items(), key=lambda x: -x[1])[:15]:
    print(f"  {b}: {count}")

with open('scripts/templates_inventory.json', 'w', encoding='utf-8') as f:
    json.dump(inventory, f, indent=2)

print("\nInventory JSON saved to scripts/templates_inventory.json")

