from pathlib import Path
import marshal
import types

ROOT = Path(".")
REC = ROOT / "_RECOVERY_FROM_VSCODE_2026-09-14"

TARGETS = [
    ("commerce", "views"),
    ("commerce", "models"),
    ("selfcheckout", "services"),
    ("selfcheckout", "views"),
    ("billing", "views"),
    ("billing", "models"),
    ("procurement", "models"),
    ("procurement", "views"),
    ("portal", "views"),
]

def load_code(path):
    with open(path, "rb") as f:
        f.read(16)
        return marshal.load(f)

def walk(code, prefix=""):
    result = []

    for const in code.co_consts:
        if isinstance(const, types.CodeType):
            name = f"{prefix}{const.co_name}" if prefix else const.co_name
            result.append((name, const.co_firstlineno, const.co_argcount))
            result.extend(walk(const, name + "."))
    return result

def py_names(path):
    if not path.exists():
        return set()

    text = path.read_text(encoding="utf-8", errors="ignore")

    names = set()

    import ast
    try:
        tree = ast.parse(text)
    except Exception:
        return names

    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            names.add(node.name)

    return names

out = []

for app, module in TARGETS:
    pyc_candidates = list((ROOT / app / "__pycache__").glob(f"{module}.cpython-314.pyc"))

    if not pyc_candidates:
        out.append(f"\n{'='*80}\n{app}/{module}.py\nNO PYTHON 3.14 PYC FOUND\n")
        continue

    pyc = max(pyc_candidates, key=lambda p: p.stat().st_mtime)
    py = ROOT / app / f"{module}.py"

    code = load_code(pyc)
    recovered = walk(code)

    recovered_names = {
        x[0].split(".")[-1]
        for x in recovered
        if x[0].split(".")[-1] not in {
            "__annotate__"
        }
    }

    current_names = py_names(py)

    missing = sorted(recovered_names - current_names)
    current_only = sorted(current_names - recovered_names)

    out.append(f"\n{'='*80}")
    out.append(f"{app}/{module}.py")
    out.append(f"{'='*80}")
    out.append(f"PYC : {pyc}")
    out.append(f"PYC SIZE : {pyc.stat().st_size:,} bytes")
    out.append(f"CURRENT PY : {py}")
    out.append(f"CURRENT PY EXISTS : {py.exists()}")
    if py.exists():
        out.append(f"CURRENT PY SIZE : {py.stat().st_size:,} bytes")

    out.append(f"\nRECOVERED OBJECTS : {len(recovered_names)}")
    out.append(f"CURRENT PY OBJECTS : {len(current_names)}")

    out.append("\n--- POSSIBLY MISSING FROM CURRENT PY ---")
    if missing:
        for x in missing:
            out.append(f"  MISSING: {x}")
    else:
        out.append("  NONE")

    out.append("\n--- CURRENT ONLY ---")
    if current_only:
        for x in current_only:
            out.append(f"  CURRENT: {x}")
    else:
        out.append("  NONE")

    out.append("\n--- RECOVERED STRUCTURE ---")
    for name, line, argc in recovered:
        if name.split(".")[-1] != "__annotate__":
            out.append(f"  {name} | line={line} | args={argc}")

report = REC / "PY_SOURCE_VS_09SEP_PYC_COMPARISON.txt"
report.write_text("\n".join(out), encoding="utf-8")

print(f"REPORT CREATED: {report}")
