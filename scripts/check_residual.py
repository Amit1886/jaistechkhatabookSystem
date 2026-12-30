import pathlib

ROOT = pathlib.Path(".")
APP_DIRS = ["templates", "commerce/templates", "crm/templates", "khataapp/templates", "billing/templates", "ledger/templates"]

residual = []
for d in APP_DIRS:
    p_dir = ROOT / d
    if not p_dir.exists():
        continue
    for p in p_dir.rglob("*.html"):
        src = p.read_text(encoding="utf-8", errors="replace")
        matches = []
        if "unified-btn-outline" in src: matches.append("unified-btn-outline")
        if "unified-report-" in src: matches.append("unified-report-")
        if "unified-table-wrap" in src: matches.append("unified-table-wrap")
        if "btn-primary-small" in src: matches.append("btn-primary-small")
        if matches:
            residual.append((str(p), matches))

print(f"Residual check: {len(residual)} files found with old classes")
for f, m in residual:
    print(f, m)

