import os

roots = [
    os.path.expandvars(r"%APPDATA%\Code\User"),
]

targets = [
    "0dfe9e00-506e-4a8e-83d2-73dad14bb31b",
    "6ed2c873-0180-4666-ac50-9a3f85f25df2",
    "d84f3346-cef9-47fc-a212-05f22012c993",
    "87efe171-7c36-4b57-b1dd-088f05c55423",
    "bb670c62-bb17-4efd-858d-22e4db2611c3",
]

print("=== SEARCHING VS CODE USER DATA ===")
print()

found = []

for root in roots:
    for dirpath, dirnames, filenames in os.walk(root):
        # Don't modify anything; only search filenames.
        for name in filenames:
            full = os.path.join(dirpath, name)

            for target in targets:
                if target.lower() in name.lower() or target.lower() in full.lower():
                    found.append((target, full))

for target, path in found:
    try:
        size = os.path.getsize(path)
    except:
        size = -1

    print(f"TARGET : {target}")
    print(f"SIZE   : {size}")
    print(f"PATH   : {path}")
    print("-" * 100)

print()
print("TOTAL MATCHES:", len(found))
