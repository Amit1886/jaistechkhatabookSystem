from core_settings.models import CompanySettings as CoreCompanySettings
from core_settings.models import TeamSupportTenantMapping

print("\n=== CORE SETTINGS COMPANY MODEL ===")
print("Fields:", [f.name for f in CoreCompanySettings._meta.get_fields()])

for c in CoreCompanySettings.objects.all():
    row = {}
    for f in CoreCompanySettings._meta.concrete_fields:
        if f.is_relation:
            row[f.name] = getattr(c, f.attname, None)
        else:
            value = getattr(c, f.name, None)
            if isinstance(value, (str, int, float, bool, type(None))):
                row[f.name] = value
    print(row)

print("\n=== MAPPING CRM COMPANY FIELD ===")
f = TeamSupportTenantMapping._meta.get_field("crm_company")
print({
    "related_model": f.related_model._meta.label,
    "field_name": f.name,
    "target_field": f.target_field.name,
    "on_delete": getattr(f.remote_field.on_delete, "__name__", str(f.remote_field.on_delete)),
})

print("\n=== EXISTING MAPPING COUNT ===")
print(TeamSupportTenantMapping.objects.count())
