import os
import re

template_dir = r"C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem\templates"
commerce_tmpl = r"C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem\commerce\templates"
crm_tmpl = r"C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem\crm\templates"
accounts_tmpl = r"C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem\accounts\templates"
billing_tmpl = r"C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem\billing\templates"
pos_tmpl = r"C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem\pos\templates"
ledger_tmpl = r"C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem\ledger\templates"

all_tmpl_dirs = [template_dir, commerce_tmpl, crm_tmpl, accounts_tmpl, billing_tmpl, pos_tmpl, ledger_tmpl]

found_kpi = []
missing_kpi = []

for t_dir in all_tmpl_dirs:
    if not os.path.exists(t_dir):
        continue
    for root, dirs, files in os.walk(t_dir):
        for f in files:
            if f.endswith(".html") and not f.startswith("_"):
                fpath = os.path.join(root, f)
                try:
                    with open(fpath, "r", encoding="utf-8", errors="ignore") as fp:
                        content = fp.read()
                        relpath = os.path.relpath(fpath, r"C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem")
                        has_ds_kpi = "ds-kpi" in content or "templates/core/components/kpi_card.html" in content or "core/components/kpi_card.html" in content
                        has_metric = "ds-metric" in content or "metric-card" in content
                        if any(term in f.lower() for term in ["list", "dashboard", "report", "summary", "catalog"]):
                            if has_ds_kpi:
                                found_kpi.append(relpath)
                            else:
                                missing_kpi.append((relpath, has_metric))
                except Exception as e:
                    pass

print(f"Templates already with ds-kpi: {len(found_kpi)}")
for p in found_kpi:
    print("  [STANDARDIZED]", p)

print(f"\nTemplates identified as list/dashboard/report needing check: {len(missing_kpi)}")
for p, has_m in missing_kpi[:30]:
    print(f"  [MISSING - has_legacy_metric={has_m}]", p)
