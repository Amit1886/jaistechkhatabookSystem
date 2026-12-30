import pathlib

base = pathlib.Path("templates/reports")
targets = []
for p in base.rglob("*.html"):
    src = p.read_text(encoding="utf-8", errors="replace")
    if any(k in src for k in ["unified-report-", "unified-table-wrap", "btn-primary-small", "btn-dark-small"]):
        targets.append(str(p))

print(f"Found report targets: {len(targets)}")
for t in targets:
    print(t)

