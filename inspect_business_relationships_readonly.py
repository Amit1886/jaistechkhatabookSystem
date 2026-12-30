from django.apps import apps
from django.contrib.auth import get_user_model
from vendors.models import Vendor
from khataapp.models import CompanySettings

User = get_user_model()

print("\n=== USER MODEL RELATIONSHIPS ===")
for field in User._meta.get_fields():
    if getattr(field, "is_relation", False):
        print(field.name, "->", getattr(getattr(field, "related_model", None), "__name__", None))

print("\n=== VENDOR MODEL RELATIONSHIPS ===")
for field in Vendor._meta.get_fields():
    if getattr(field, "is_relation", False):
        print(field.name, "->", getattr(getattr(field, "related_model", None), "__name__", None))

print("\n=== COMPANY SETTINGS RELATIONSHIPS ===")
for field in CompanySettings._meta.get_fields():
    if getattr(field, "is_relation", False):
        print(field.name, "->", getattr(getattr(field, "related_model", None), "__name__", None))

print("\n=== MODELS WITH COMPANY / BUSINESS / TENANT IN NAME ===")
for model in apps.get_models():
    label = model._meta.label
    if any(word in label.lower() for word in ("company", "business", "tenant", "vendor")):
        print(label)
