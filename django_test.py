import os
import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "khatapro.settings")
django.setup()

from django.test import Client

c = Client()
r = c.get("/enterprise/enterprise-dashboard-hub")
print("Status:", r.status_code)
content = r.content
print("Has master_ui_system link:", b"master_ui_system" in content)
print("Has enterprise_admin.js:", b"enterprise_admin.js" in content)
print("Has data-be-realtime-status:", b"data-be-realtime-status" in content)
print("Has ws/enterprise/dashboard:", b"ws/enterprise/dashboard" in content)
print("Has bootstrap CSS:", b"bootstrap-5.3.3.min.css" in content)
print("Has tailwind CSS:", b"tailwind-2.2.19.min.css" in content)
print("Has select2 CSS:", b"select2-4.1.0.min.css" in content)
print("Has master_ui CSS:", b"master_ui_system.css" in content)
print("Has enterprise_admin CSS:", b"enterprise_admin.css" in content)
print("Page title:", r.context.get("title", "N/A"))