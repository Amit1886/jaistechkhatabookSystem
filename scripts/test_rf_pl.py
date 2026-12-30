import os
import sys

# Setup Django Environment
sys.path.insert(0, r"C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem")
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "khatapro.settings")
os.environ["LIGHTWEIGHT_DEPLOYMENT"] = "True"
os.environ["PYTHONIOENCODING"] = "utf-8"

import django
django.setup()

from django.test import RequestFactory
from django.contrib.auth import get_user_model
from reports.views import profit_loss

u = get_user_model().objects.filter(is_superuser=True).first()
rf = RequestFactory()
req = rf.get('/reports/profit-loss/')
req.user = u
res = profit_loss(req)
print('status:', res.status_code)
content = res.content.decode('utf-8')
print('income in content:', 'Total Revenue' in content)
print('has rupee symbol:', '&#8377;' in content or '₹' in content)

