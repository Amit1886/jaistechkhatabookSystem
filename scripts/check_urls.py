import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["DJANGO_SETTINGS_MODULE"] = "khatapro.settings"
os.environ["LIGHTWEIGHT_DEPLOYMENT"] = "True"

import django
django.setup()

from django.urls import resolve, reverse

urls_to_test = [
    "analytics:dashboard",
    "analytics:sales_analytics",
    "analytics:purchase_analytics",
    "analytics:inventory_analytics",
    "analytics:product_profitability",
    "analytics:expense_analytics",
    "analytics:profit_loss",
    "analytics:cash_flow",
    "analytics:stock_alerts",
    "analytics:business_advisor",
    "analytics:api_dashboard_summary",
]

for u in urls_to_test:
    path = reverse(u)
    match = resolve(path)
    print(f"URL: {u} -> {path} (view={match.func.__name__})")

export_url = reverse("analytics:export_report", kwargs={"report_type": "sales"})
print(f"Export URL: analytics:export_report -> {export_url}")
print("All URL reverse lookups passed successfully!")
