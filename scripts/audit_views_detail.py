import os
import re

BASE_DIR = r"C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem"

def audit_views():
    path = os.path.join(BASE_DIR, "reports", "views.py")
    with open(path, "r", encoding="utf-8") as f:
        text = f.read()

    pattern = r"def\s+([a-zA-Z0-9_]+)\s*\([^)]*\):"
    matches = list(re.finditer(pattern, text))
    print(f"Auditing {len(matches)} functions in reports/views.py...\n")

    for i, m in enumerate(matches):
        fn_name = m.group(1)
        start = m.start()
        end = matches[i+1].start() if i + 1 < len(matches) else len(text)
        fn_body = text[start:end]

        # Feature gate
        gate = re.findall(r'_require_feature\s*\(\s*request\s*,\s*["\']([^"\']+)["\']\s*,\s*["\']([^"\']+)["\']\)', fn_body)
        
        # Render template
        renders = re.findall(r'render\s*\(\s*request\s*,\s*["\']([^"\']+)["\']', fn_body)

        # Filters/Search
        has_q = "request.GET.get" in fn_body
        params = re.findall(r'request\.GET\.get\s*\(\s*["\']([^"\']+)["\']', fn_body)

        # Pagination
        has_page = "Paginator" in fn_body or "page_obj" in fn_body or "paginate" in fn_body

        # Tenant isolation
        tenant = "owner=request.user" in fn_body or "owner_id=request.user.id" in fn_body or "user=request.user" in fn_body

        print(f"View: {fn_name:24} | Template: {str(renders):35} | Gate: {str(gate):30} | Params: {params[:4]} | Tenant: {tenant}")

if __name__ == "__main__":
    audit_views()

