import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["DJANGO_SETTINGS_MODULE"] = "khatapro.settings"
os.environ["LIGHTWEIGHT_DEPLOYMENT"] = "1"
import django
django.setup()

from platform_identity.models import Tenant, Company, Branch, TenantMembership
from django.contrib.auth import get_user_model
User = get_user_model()

print("Tenants in platform_identity.Tenant:")
for t in Tenant.objects.all():
    print(f"  Tenant id={t.id}, name={t.name}, owner={t.owner_id}")

print("\nCompanies in platform_identity.Company:")
for c in Company.objects.all():
    print(f"  Company id={c.id}, name={c.name}, tenant={c.tenant_id}")

print("\nTenantMemberships:")
for m in TenantMembership.objects.all():
    print(f"  User {m.user_id} -> Tenant {m.tenant_id}, role={m.role}, is_active={m.is_active}")

print("\nUser parent hierarchy:")
for u in User.objects.all()[:10]:
    print(f"  User id={u.id}, username={u.username}, role={u.role}, parent={u.parent_id}")
