import marshal
import types
from pathlib import Path

ROOT = Path.cwd()

FILES = [
    r"commerce\__pycache__\views.cpython-314.pyc",
    r"selfcheckout\__pycache__\services.cpython-314.pyc",
    r"billing\__pycache__\views.cpython-314.pyc",
    r"commerce\__pycache__\models.cpython-314.pyc",
    r"selfcheckout\__pycache__\views.cpython-314.pyc",
    r"procurement\__pycache__\models.cpython-314.pyc",
    r"billing\__pycache__\models.cpython-314.pyc",
    r"procurement\__pycache__\views.cpython-314.pyc",
    r"portal\__pycache__\views.cpython-314.pyc",
    r"portal\__pycache__\services.cpython-314.pyc",
]

def walk(code):
    yield code

    for c in code.co_consts:
        if isinstance(c, types.CodeType):
            yield from walk(c)

def inspect(path):

    print("\n" + "=" * 100)
    print("FILE:", path)
    print("SIZE:", path.stat().st_size, "bytes")
    print("=" * 100)

    try:
        data = path.read_bytes()
        code = marshal.loads(data[16:])

        print("SOURCE FILENAME:", code.co_filename)

        print("\nTOP LEVEL IMPORTS / NAMES:")
        for name in code.co_names:
            print(" ", name)

        print("\nCLASSES / FUNCTIONS / METHODS:")

        for obj in walk(code):

            if obj.co_name == "<module>":
                continue

            indent = "  "

            if obj.co_argcount:
                args = obj.co_varnames[:obj.co_argcount]
            else:
                args = ()

            print(
                f"{indent}{obj.co_name}"
                f" | line={obj.co_firstlineno}"
                f" | args={', '.join(args)}"
            )

    except Exception as e:
        print("ERROR:", type(e).__name__, e)

for f in FILES:

    path = ROOT / f

    if path.exists():
        inspect(path)
    else:
        print("\nMISSING:", f)

