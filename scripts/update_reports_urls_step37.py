with open("jaistechkhatabookSystem/reports/urls.py", "r", encoding="utf-8") as f:
    text = f.read()

target = '    path("intelligence/export/<str:dimension>/", views.retail_intelligence_export_csv_view, name="retail_intelligence_export_csv"),'
replacement = '''    path("intelligence/export/<str:dimension>/", views.retail_intelligence_export_csv_view, name="retail_intelligence_export_csv"),

    # -----------------------------
    # Step 37 Business Automation & Alerts
    # -----------------------------
    path("alerts/", views.business_alerts_center_view, name="business_alerts_center"),
    path("alerts/acknowledge/<int:alert_id>/", views.acknowledge_alert_api, name="acknowledge_alert_api"),
    path("alerts/evaluate/", views.trigger_alert_evaluation_api, name="trigger_alert_evaluation_api"),'''

if target in text:
    text = text.replace(target, replacement)
    with open("jaistechkhatabookSystem/reports/urls.py", "w", encoding="utf-8") as f:
        f.write(text)
    print("SUCCESS")
else:
    print("TARGET NOT FOUND")

