import os, sys, django
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'khatapro.settings')
os.environ['LIGHTWEIGHT_DEPLOYMENT'] = 'True'
django.setup()

from django.urls import resolve, reverse
from core.page_registry import page_registry
import inspect

batch1_keys = ['company_profile', 'company_settings', 'payment_gateways', 'payment_operations', 'company_users']

for k in batch1_keys:
    p = page_registry.get(k)
    url = reverse(p.url_name)
    m = resolve(url)
    print(f"=== {k} ({url}) ===")
    print("Function:", m.func)
    try:
        lines = inspect.getsource(m.func)
        templates = [l for l in lines.splitlines() if 'render(' in l or 'template_name' in l or '.html' in l]
        print("Template hints:", templates[:3])
    except Exception as e:
        print("Inspect err:", e)
