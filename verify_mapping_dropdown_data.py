from apps.platform.identity.models import Tenant, Company, Branch
from core_settings.models import CompanySettings

print("=== ACTIVE TENANTS ===")
for t in Tenant.objects.filter(status="active"):
    print(t.pk, t.name, t.status)

print("\n=== ACTIVE COMPANIES ===")
for c in Company.objects.filter(
    is_active=True, tenant__status="active"
).select_related("tenant"):
    print(c.pk, c.tenant.name, "/", c.name)

print("\n=== ACTIVE BRANCHES ===")
for b in Branch.objects.filter(
    is_active=True, tenant__status="active",
    company__is_active=True
).select_related("tenant", "company"):
    print(b.pk, b.tenant.name, "/", b.company.name, "/", b.name)

print("\n=== CRM COMPANIES ===")
for c in CompanySettings.objects.all():
    print(c.pk, c.company_name)
