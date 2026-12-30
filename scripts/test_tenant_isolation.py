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
u2 = User.objects.filter(is_active=True).exclude(username="Shadab").first()
if u2:
    print("Testing isolated user:", u2.username)
    s, e = get_date_range("this_year")
    engine = BusinessAnalyticsEngine(u2, s, e)
    res = engine.get_dashboard_summary()
    print("User 2 Gross Sales:", res["kpis"]["gross_sales"])
    print("User 2 Products:", res["inventory"]["total_products_count"])
