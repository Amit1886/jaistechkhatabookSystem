import os
import sys

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE_DIR)

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'khatapro.settings')
os.environ['LIGHTWEIGHT_DEPLOYMENT'] = 'True'

import django
django.setup()

from reports import urls as reports_urls

print(f"Total patterns in reports.urls: {len(reports_urls.urlpatterns)}")
for p in reports_urls.urlpatterns:
    name = getattr(p, 'name', '')
    pattern = str(p.pattern)
    callback = getattr(p, 'callback', None)
    cb_name = getattr(callback, '__name__', str(callback))
    print(f"Pattern: {pattern:35} | Route: reports:{name:25} | View: {cb_name}")

