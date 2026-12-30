import os

path = os.path.join(os.path.dirname(__file__), "..", "scripts", "run_all_master_regressions.py")

with open(path, "r", encoding="utf-8") as f:
    text = f.read()

target = """def run_suite(script_name):
    cmd = [sys.executable, str(BASE_DIR / "scripts" / script_name)]
    print(f"\\n>>> EXECUTING: {script_name}...")
    proc = subprocess.run(cmd, capture_output=True, text=True)"""

replacement = """def run_suite(script_name):
    cmd = [sys.executable, str(BASE_DIR / "scripts" / script_name)]
    print(f"\\n>>> EXECUTING: {script_name}...")
    sub_env = os.environ.copy()
    sub_env["PYTHONIOENCODING"] = "utf-8"
    proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", env=sub_env)"""

assert target in text, "target not found"
text = text.replace(target, replacement, 1)

# Also ensure verify_final_pos_acceptance.py is added to the suites list
suites_target = '    "verify_step37_business_automation.py",'
suites_replacement = '    "verify_step37_business_automation.py",\n    "verify_final_pos_acceptance.py",'
if suites_target in text and "verify_final_pos_acceptance.py" not in text:
    text = text.replace(suites_target, suites_replacement, 1)

with open(path, "w", encoding="utf-8") as f:
    f.write(text)

print("Updated run_all_master_regressions.py with UTF-8 encoding and verify_final_pos_acceptance suite!")

