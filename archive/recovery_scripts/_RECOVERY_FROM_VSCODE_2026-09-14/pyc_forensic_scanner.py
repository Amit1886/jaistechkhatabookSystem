import os
import sys
import marshal
import dis
import struct
import types
from pathlib import Path
from datetime import datetime

ROOT = Path.cwd()
OUT = ROOT / "_RECOVERY_FROM_VSCODE_2026-09-14" / "PYC_FORENSIC_08_09_REPORT.txt"

APPS = [
    "enterprise_control_center","content_studio","marketing","crm",
    "billing","gst_core","commerce","online_store","smart_bi",
    "ai_engine","chatbot","selfcheckout","procurement","products",
    "ledger","pos","mobileapi","accounts","notifications","portal",
    "leads","sms_center","api_integrations"
]

START = datetime(2026, 9, 8, 0, 0, 0)
END   = datetime(2026, 9, 10, 0, 0, 0)

def all_code_objects(code):
    yield code
    for c in code.co_consts:
        if isinstance(c, types.CodeType):
            yield from all_code_objects(c)

def safe_const(value):
    if isinstance(value, (str, int, float, bool, type(None))):
        s = repr(value)
        if len(s) <= 300:
            return s
    return None

def inspect_pyc(path):

    result = []

    result.append("=" * 100)
    result.append(f"FILE: {path}")
    result.append(f"SIZE: {path.stat().st_size} bytes")
    result.append(
        f"TIME: {datetime.fromtimestamp(path.stat().st_mtime).strftime('%Y-%m-%d %H:%M:%S')}"
    )
    result.append("=" * 100)

    try:
        data = path.read_bytes()

        if len(data) < 16:
            result.append("ERROR: File too small")
            return result

        # Python 3.3+ pyc header is normally 16 bytes
        header = data[:16]
        code = marshal.loads(data[16:])

        result.append(f"MARSHAL LOAD: SUCCESS")
        result.append(f"CODE FILENAME: {code.co_filename}")

        result.append("")
        result.append("TOP LEVEL NAMES:")
        for name in code.co_names:
            result.append(f"  {name}")

        result.append("")
        result.append("CODE OBJECTS:")

        for obj in all_code_objects(code):

            if obj is code:
                label = "<module>"
            else:
                label = obj.co_name

            result.append("")
            result.append(
                f"  NAME={label} | LINE={obj.co_firstlineno}"
            )

            if obj.co_varnames:
                result.append(
                    "    VARS: " +
                    ", ".join(obj.co_varnames[:80])
                )

            if obj.co_names:
                result.append(
                    "    NAMES: " +
                    ", ".join(obj.co_names[:120])
                )

        result.append("")
        result.append("IMPORTANT STRING CONSTANTS:")

        seen = set()

        for obj in all_code_objects(code):
            for value in obj.co_consts:

                if isinstance(value, str):

                    text = value.strip()

                    if not text:
                        continue

                    if len(text) > 300:
                        continue

                    if text in seen:
                        continue

                    seen.add(text)

                    lower = text.lower()

                    keywords = [
                        "django",
                        "model",
                        "user",
                        "company",
                        "customer",
                        "supplier",
                        "invoice",
                        "order",
                        "gst",
                        "payment",
                        "dashboard",
                        "api",
                        "url",
                        "permission",
                        "role",
                        "crm",
                        "lead",
                        "subscription",
                        "enterprise",
                        "billing",
                        "product",
                        "warehouse",
                        "inventory",
                        "report",
                        "analytics",
                        "notification",
                        "credit",
                        "finance",
                        "marketing",
                        "content",
                        "brand"
                    ]

                    if any(k in lower for k in keywords):
                        result.append(f"  {repr(text)}")

        result.append("")
        result.append("DISASSEMBLY:")
        result.append("-" * 100)

        for obj in all_code_objects(code):

            result.append("")
            result.append(
                f"### {obj.co_name} (line {obj.co_firstlineno})"
            )

            try:
                instructions = dis.Bytecode(obj)

                for ins in instructions:

                    arg = "" if ins.argrepr is None else ins.argrepr

                    result.append(
                        f"  {ins.offset:5} "
                        f"{ins.opname:28} "
                        f"{arg}"
                    )

            except Exception as e:
                result.append(f"  DISASSEMBLY ERROR: {e}")

    except Exception as e:
        result.append(f"ERROR: {type(e).__name__}: {e}")

    return result


def main():

    files = []

    for app in APPS:

        folder = ROOT / app

        if not folder.exists():
            continue

        for path in folder.rglob("*.pyc"):

            try:
                dt = datetime.fromtimestamp(path.stat().st_mtime)

                if START <= dt < END:
                    files.append(path)

            except Exception:
                pass

    files.sort(key=lambda p: p.stat().st_mtime)

    print(f"Found {len(files)} forensic .pyc files")

    OUT.parent.mkdir(parents=True, exist_ok=True)

    with OUT.open("w", encoding="utf-8", errors="replace") as f:

        f.write(
            "===== PYTHON BYTECODE FORENSIC REPORT =====\n"
        )

        f.write(
            f"Generated: {datetime.now()}\n"
        )

        f.write(
            f"Python: {sys.version}\n"
        )

        f.write(
            f"Files: {len(files)}\n\n"
        )

        for index, path in enumerate(files, 1):

            print(
                f"[{index}/{len(files)}] {path}"
            )

            try:
                relative = path.relative_to(ROOT)
            except Exception:
                relative = path

            for line in inspect_pyc(path):
                f.write(line + "\n")

            f.write("\n\n")

    print("")
    print("DONE")
    print(OUT)


if __name__ == "__main__":
    main()
