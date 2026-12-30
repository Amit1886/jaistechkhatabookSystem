import importlib.util
for pkg in ["playwright", "selenium", "requests", "urllib3"]:
    spec = importlib.util.find_spec(pkg)
    print(f"{pkg}: {'Available' if spec else 'Not installed'}")

