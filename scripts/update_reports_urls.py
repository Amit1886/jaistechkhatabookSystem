p = r"C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem\reports\urls.py"
with open(p, "r", encoding="utf-8") as f:
    lines = f.readlines()

new_lines = []
for line in lines:
    if line.strip() == "]":
        new_lines.append("\n    # -----------------------------\n")
        new_lines.append("    # Step 36 Retail Intelligence & Analytics\n")
        new_lines.append("    # -----------------------------\n")
        new_lines.append('    path("intelligence/", views.retail_intelligence_dashboard_view, name="retail_intelligence_dashboard"),\n')
        new_lines.append('    path("intelligence/api/", views.retail_intelligence_api, name="retail_intelligence_api"),\n')
        new_lines.append('    path("intelligence/export/<str:dimension>/", views.retail_intelligence_export_csv_view, name="retail_intelligence_export_csv"),\n')
    new_lines.append(line)

with open(p, "w", encoding="utf-8") as f:
    f.writelines(new_lines)

print("Updated reports/urls.py successfully.")

