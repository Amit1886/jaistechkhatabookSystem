from django.contrib.auth import get_user_model
from vendors.models import Vendor
from khataapp.models import CompanySettings
from apps.platform.identity.models import TenantMembership

User = get_user_model()

print("\n=== SHADAB SUPERUSER ===")
for u in User.objects.filter(email__iexact="Shadab@gmail.com"):
    print({
        "id": u.pk,
        "email": u.email,
        "username": u.get_username(),
        "is_superuser": u.is_superuser,
        "is_staff": u.is_staff,
        "active": u.is_active,
        "seller_id": getattr(u, "seller_id", None),
    })

print("\n=== SHADAB TRADERS VENDOR ===")
for v in Vendor.objects.filter(name__icontains="Shadab Traders").select_related("owner"):
    print({
        "vendor_id": v.pk,
        "vendor_name": v.name,
        "owner_id": v.owner_id,
        "owner_email": v.owner.email,
        "active": v.is_active,
    })

print("\n=== CRM COMPANY SETTINGS ===")
for c in CompanySettings.objects.all():
    print({"id": c.pk, "company_name": c.company_name})

print("\n=== SHADAB TENANT MEMBERSHIPS ===")
for m in TenantMembership.objects.filter(user__email__iexact="Shadab@gmail.com").select_related("tenant", "user"):
    print({
        "membership_id": m.pk,
        "tenant": m.tenant.name,
        "active": m.is_active,
        "is_owner": m.is_owner,
        "company_id": str(m.company_id),
        "branch_id": str(m.branch_id),
    })
