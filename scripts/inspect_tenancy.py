import os
import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["DJANGO_SETTINGS_MODULE"] = "khatapro.settings"
os.environ["LIGHTWEIGHT_DEPLOYMENT"] = "1"
import django
django.setup()

from django.apps import apps
from django.contrib.auth import get_user_model
User = get_user_model()

print("User model:", User)
print("User fields:", [f.name for f in User._meta.get_fields()])

# Check company/tenant models across all apps
matching_models = []
for model in apps.get_models():
    mname = model._meta.model_name
    if any(k in mname for k in ["company", "tenant", "branch", "business", "profile"]):
        matching_models.append(f"{model._meta.app_label}.{model.__name__}")
print("Candidate tenant models:", matching_models)

# Inspect user #1 (admin) and user #2
u1 = User.objects.filter(id=1).first()
u2 = User.objects.filter(id=2).first()
print(f"User 1: {u1}, email={u1.email if u1 else None}")
if u1:
    for rel in ["profile", "company", "business", "tenant"]:
        if hasattr(u1, rel):
            print(f"  u1.{rel} = {getattr(u1, rel)}")

print(f"User 2: {u2}, email={u2.email if u2 else None}")
if u2:
    for rel in ["profile", "company", "business", "tenant"]:
        if hasattr(u2, rel):
            print(f"  u2.{rel} = {getattr(u2, rel)}")
