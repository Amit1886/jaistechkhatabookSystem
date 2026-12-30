import os, sys
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE_DIR)
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'khatapro.settings')
os.environ['LIGHTWEIGHT_DEPLOYMENT'] = 'True'
import django
django.setup()

from django.test import Client
c = Client() # anonymous

urls = [
    '/store/demo/',
    '/store/demo/vendor/',
    '/store/shadab-traders/',
    '/store/shadab-traders/vendor/products/',
    '/store/shadab-traders/vendor/settings/payments/',
    '/store/shadab-traders/vendor/settings/plan/'
]

for url in urls:
    resp = c.get(url)
    loc = resp.get('Location', '')
    print(f"ANON {url} -> status={resp.status_code}, redirect='{loc}'")

