import os
import json
import django

os.environ["DJANGO_SETTINGS_MODULE"] = "khatapro.local_ui_test_settings"
django.setup()

from django.contrib.auth import get_user_model
from django.db import transaction
from django.test import Client
from django.utils import timezone
from datetime import timedelta
from apps.platform.identity.models import Tenant, Company, TenantMembership
from accounts.models import UserProfile
from billing.models import Plan, Subscription

User = get_user_model()

ROUTES = [
    "/settings/company/",
    "/settings/company/profile/",
    "/settings/company/users/",
    "/settings/company/branches/",
    "/settings/company/roles/",
    "/settings/company/reports/",
    "/settings/company/backup/",
]

results = {}

with transaction.atomic():
    sid = transaction.savepoint()
    admin = User.objects.get(username="local_ui_admin")
    admin_mem = TenantMembership.objects.filter(user=admin, is_active=True).first()
    if admin_mem:
        tenant = admin_mem.tenant
        company = admin_mem.company
    else:
        tenant = Tenant.objects.create(name="Tmp Tenant 24575", slug="tmp-tenant-24575", status=Tenant.Status.ACTIVE)
        company = Company.objects.create(tenant=tenant, name="Tmp Company 24575", is_active=True)
    plan = Plan.objects.filter(active=True).first()
    crm_company = UserProfile.objects.filter(user=admin).first().company

    # Test Owner
    c_owner = Client()
    c_owner.force_login(admin)
    results["owner"] = {r: c_owner.get(r, HTTP_HOST="127.0.0.1").status_code for r in ROUTES}
    results["owner"]["POST_backup_export_no_confirm_or_get"] = c_owner.get("/settings/company/backup/export/", HTTP_HOST="127.0.0.1").status_code

    for role in ["manager", "accountant", "sales", "inventory", "staff"]:
        uname = f"tmp_24575_{role}"
        u = User.objects.create_user(username=uname, email=f"{uname}@example.com", password="TmpPass!234", role=role)
        UserProfile.objects.update_or_create(user=u, defaults={"company": crm_company})
        TenantMembership.objects.create(user=u, tenant=tenant, company=company, is_owner=False, is_active=True)
        if plan:
            Subscription.objects.create(
                user=u,
                plan=plan,
                status="active",
                start_date=timezone.now(),
                end_date=timezone.now() + timedelta(days=30),
            )
        c = Client()
        c.force_login(u)
        row = {r: c.get(r, HTTP_HOST="127.0.0.1").status_code for r in ROUTES}
        row["POST_profile"] = c.post("/settings/company/profile/", {"name": "Hacked"}, HTTP_HOST="127.0.0.1").status_code
        row["POST_branches"] = c.post("/settings/company/branches/", {"action": "create", "name": "HackedBranch"}, HTTP_HOST="127.0.0.1").status_code
        row["POST_backup_export"] = c.post("/settings/company/backup/export/", {}, HTTP_HOST="127.0.0.1").status_code
        row["POST_backup_restore"] = c.post("/settings/company/backup/restore/", {"confirm_restore": "1"}, HTTP_HOST="127.0.0.1").status_code
        results[role] = row

    transaction.savepoint_rollback(sid)

print(json.dumps(results, indent=2))
