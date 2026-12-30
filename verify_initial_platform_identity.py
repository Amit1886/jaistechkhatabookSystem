from apps.platform.identity.models import Tenant, Company, Branch, TenantMembership
from core_settings.models import CompanySettings, TeamSupportTenantMapping

for model in (Tenant, Company, Branch, TenantMembership):
    print(model.__name__, "count =", model.objects.count())

for t in Tenant.objects.all():
    print("TENANT:", t.pk, t.name, t.slug, t.status, "owner_id=", t.owner_id)

for c in Company.objects.select_related("tenant"):
    print("COMPANY:", c.pk, c.name, "tenant_id=", c.tenant_id, "active=", c.is_active)

for b in Branch.objects.select_related("tenant", "company"):
    print("BRANCH:", b.pk, b.name, b.code, "tenant_id=", b.tenant_id, "company_id=", b.company_id)

for m in TenantMembership.objects.select_related("user", "tenant", "company", "branch"):
    print("MEMBERSHIP:", m.pk, "user_id=", m.user_id, m.user.username,
          "tenant_id=", m.tenant_id, "company_id=", m.company_id,
          "branch_id=", m.branch_id, "active=", m.is_active, "owner=", m.is_owner)

print("CRM mapping count:", TeamSupportTenantMapping.objects.count())
