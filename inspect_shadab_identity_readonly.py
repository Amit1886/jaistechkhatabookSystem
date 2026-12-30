from django.apps import apps
from django.contrib.auth import get_user_model

User = get_user_model()

print("\n=== USERS MATCHING SHADAB ===")
for u in User.objects.filter(username__icontains="shadab").order_by("id"):
    print({
        "id": u.pk,
        "username": u.get_username(),
        "email": getattr(u, "email", ""),
        "active": u.is_active,
        "staff": u.is_staff,
        "superuser": u.is_superuser,
    })

print("\n=== RELEVANT COMPANY / TENANT RECORDS ===")
for model_name in (
    "CompanySettings", "Tenant", "Company", "Branch",
    "TenantMembership", "TeamSupportTenantMapping"
):
    matches = [
        m for m in apps.get_models()
        if m.__name__ == model_name
    ]
    for Model in matches:
        print(f"\n[{Model._meta.label}]")
        try:
            qs = Model.objects.all()
            searchable = [
                f.name for f in Model._meta.fields
                if f.name in ("name", "company_name", "username", "slug", "status")
            ]
            for field in searchable:
                if field in ("name", "company_name", "username", "slug"):
                    qs = qs.filter(**{f"{field}__icontains": "shadab"})
                    break
            print("Matching records:", qs.count())
            for obj in qs[:20]:
                print({
                    f.name: str(getattr(obj, f.name, ""))
                    for f in Model._meta.fields
                    if f.name in (
                        "id", "name", "company_name", "slug", "status",
                        "tenant", "company", "branch", "user",
                        "is_active", "is_owner", "crm_company",
                        "platform_company", "approved_by", "approved_at"
                    )
                })
        except Exception as exc:
            print("READ ERROR:", str(exc))
