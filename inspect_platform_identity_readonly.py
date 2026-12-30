from apps.platform.identity.models import Tenant, Company, Branch, TenantMembership
from core_settings.models import TeamSupportTenantMapping

print("\n=== TENANTS ===")
for x in Tenant.objects.all().order_by("name"):
    print({
        "id": str(x.pk), "name": x.name,
        "slug": x.slug, "status": x.status,
        "owner_id": x.owner_id,
    })

print("\n=== PLATFORM COMPANIES ===")
for x in Company.objects.all().order_by("name"):
    print({
        "id": str(x.pk), "name": x.name,
        "tenant_id": str(x.tenant_id),
        "active": x.is_active,
    })

print("\n=== PLATFORM BRANCHES ===")
for x in Branch.objects.all().order_by("name"):
    print({
        "id": str(x.pk), "name": x.name,
        "tenant_id": str(x.tenant_id),
        "company_id": str(x.company_id),
        "active": x.is_active,
    })

print("\n=== TENANT MEMBERSHIPS ===")
for x in TenantMembership.objects.select_related("user", "tenant").all().order_by("id"):
    print({
        "id": x.pk, "user_id": x.user_id,
        "username": x.user.get_username(),
        "tenant": x.tenant.name,
        "company_id": str(x.company_id),
        "branch_id": str(x.branch_id),
        "active": x.is_active, "owner": x.is_owner,
    })

print("\n=== EXISTING MAPPINGS ===")
for x in TeamSupportTenantMapping.objects.select_related(
    "crm_company", "tenant", "platform_company", "branch"
).all():
    print({
        "crm_company": x.crm_company.company_name,
        "tenant": x.tenant.name,
        "platform_company": x.platform_company.name,
        "branch": x.branch.name if x.branch_id else None,
        "approved_by_id": x.approved_by_id,
    })
