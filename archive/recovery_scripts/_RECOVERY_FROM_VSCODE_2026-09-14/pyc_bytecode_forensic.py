from pathlib import Path
import marshal
import dis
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

def walk(code):
    yield code
    for const in code.co_consts:
        if isinstance(const, types.CodeType):
            yield from walk(const)

out = []

for app, module in TARGETS:
    pyc = ROOT / app / "__pycache__" / f"{module}.cpython-314.pyc"

    if not pyc.exists():
        continue

    root_code = load_code(pyc)

    out.append("\n" + "=" * 100)
    out.append(f"FILE: {app}/{module}.py")
    out.append(f"PYC SIZE: {pyc.stat().st_size:,}")
    out.append("=" * 100)

    for code in walk(root_code):
        if code.co_name == "__annotate__":
            continue

        out.append(f"\n### {code.co_name} | line={code.co_firstlineno}")

        if code.co_names:
            out.append("NAMES:")
            out.append("  " + ", ".join(map(str, code.co_names)))

        if code.co_consts:
            strings = []
            for c in code.co_consts:
                if isinstance(c, str) and c.strip():
                    s = c.replace("\n", "\\n")
                    if len(s) > 250:
                        s = s[:250] + "..."
                    strings.append(repr(s))

            if strings:
                out.append("STRINGS:")
                for s in strings:
                    out.append("  " + s)

        out.append("BYTECODE:")
        try:
            instructions = dis.Bytecode(code)
            for ins in instructions:
                arg = "" if ins.argrepr is None else f" {ins.argrepr}"
                out.append(
                    f"  {ins.offset:5} {ins.opname:<28}{arg}"
                )
        except Exception as e:
            out.append(f"  [DISASSEMBLY ERROR] {e}")

report = REC / "PYC_BYTECODE_FORENSIC_REPORT.txt"
report.write_text("\n".join(out), encoding="utf-8")

print(f"REPORT CREATED: {report}")
print(f"SIZE: {report.stat().st_size:,} bytes")
