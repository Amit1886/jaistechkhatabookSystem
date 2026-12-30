import os
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'khatapro.settings')
import django
django.setup()

from django.contrib.auth import get_user_model
from django.apps import apps

User = get_user_model()
print('=== USERS ===')
for u in User.objects.all()[:15]:
    company = getattr(u, 'company', None) or getattr(u, 'tenant', None)
    print(f'User {u.id}: username="{u.username}", superuser={u.is_superuser}, staff={u.is_staff}, company={company}')

# Check company / tenant models
for m in apps.get_models():
    if m.__name__.lower() in ['company', 'tenant', 'business', 'organization']:
        print(f'{m._meta.app_label}.{m.__name__}: count={m.objects.count()}')
        for obj in m.objects.all()[:5]:
            print('  ', obj)
