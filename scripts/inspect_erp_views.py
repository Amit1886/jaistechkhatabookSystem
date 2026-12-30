import os
import re
import json

BASE_DIR = r"C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem"

def inspect_erp_views():
    path = os.path.join(BASE_DIR, "reports", "erp_views.py")
    if not os.path.exists(path):
        print("erp_views.py not found")
        return
    with open(path, "r", encoding="utf-8") as f:
        content = f.read()

    # Find def <name>(request...): and renders
    pattern = r"def\s+([a-zA-Z0-9_]+)\s*\([^)]*\):"
    funcs = list(re.finditer(pattern, content))
    print(f"Total functions in erp_views.py: {len(funcs)}")
    for i, match in enumerate(funcs):
        fn_name = match.group(1)
        start = match.start()
        end = funcs[i+1].start() if i + 1 < len(funcs) else len(content)
        body = content[start:end]
        renders = re.findall(r"render\s*\(\s*request\s*,\s*['\"]([^'\"]+)['\"]", body)
        # Check permissions / decorators
        decorators = re.findall(r"@([^\n]+)", content[max(0, start-200):start])
        print(f"FN: {fn_name:25} -> Renders: {renders} | Decorators: {decorators[-2:] if decorators else []}")

if __name__ == "__main__":
    inspect_erp_views()

