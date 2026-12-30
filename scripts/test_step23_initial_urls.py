import os, sys
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE_DIR)
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'khatapro.settings')
os.environ['LIGHTWEIGHT_DEPLOYMENT'] = 'True'
import django
django.setup()

from django.test import Client
from django.contrib.auth import get_user_model
User = get_user_model()
u = User.objects.filter(is_staff=True).first() or User.objects.first()

c = Client()
if u:
    c.force_login(u)
    print(f"Logged in as: {u.username}")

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
    print(f"{url} -> status={resp.status_code}, redirect='{loc}'")
