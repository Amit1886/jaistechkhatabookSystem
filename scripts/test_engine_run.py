import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["DJANGO_SETTINGS_MODULE"] = "khatapro.settings"
os.environ["LIGHTWEIGHT_DEPLOYMENT"] = "True"

import django
django.setup()

from django.contrib.auth import get_user_model
from analytics.services.analytics_engine import BusinessAnalyticsEngine, get_date_range

User = get_user_model()
user = User.objects.first()
print(f"Testing engine for user: {user.username} (id={user.id})")

start_date, end_date = get_date_range("this_year")
print(f"Date range: {start_date} to {end_date}")

engine = BusinessAnalyticsEngine(user, start_date, end_date)
summary = engine.get_dashboard_summary()

print("KPIs:")
for k, v in summary["kpis"].items():
    print(f"  {k}: {v}")

print(f"Advisor insights: {len(summary['advisor'])} items")
for a in summary["advisor"]:
    print(f"  [{a['category']}] {a['title']}: {a['description']}")

print("Engine test completed successfully!")
