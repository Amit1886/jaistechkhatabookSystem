from apps.platform.identity.models import Tenant, Company, Branch, TenantMembership
from core_settings.models import CompanySettings, TeamSupportTenantMapping

models = (Tenant, Company, Branch, TenantMembership)

for model in models:
    print(f"\n=== {model.__name__} ===")
    for field in model._meta.fields:
        print(
            field.name,
            "| type=", field.get_internal_type(),
            "| null=", field.null,
            "| blank=", field.blank,
            "| default=", field.default,
            "| choices=", getattr(field, "choices", None),
        )
    if hasattr(model, "Meta"):
        print("constraints:", model._meta.constraints)
        print("unique_together:", model._meta.unique_together)

print("\n=== EXISTING RECORD CHECK ===")
for model in models:
    print(model.__name__, model.objects.count())

print("CRM ID 1 exists:", CompanySettings.objects.filter(pk=1).exists())
print("Mappings:", TeamSupportTenantMapping.objects.count())
