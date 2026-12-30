import os
import json
from datetime import timedelta
import django

os.environ["DJANGO_SETTINGS_MODULE"] = "khatapro.local_ui_test_settings"
django.setup()

from django.contrib.auth import get_user_model
from django.utils import timezone
from playwright.sync_api import sync_playwright
from accounts.models import UserProfile
from apps.platform.identity.models import Tenant, Company, TenantMembership
from billing.models import Plan, Subscription

User = get_user_model()
BASE = "http://127.0.0.1:8766"
ROUTES = [
    "/settings/company/",
    "/settings/company/profile/",
    "/settings/company/users/",
    "/settings/company/branches/",
    "/settings/company/roles/",
    "/settings/company/reports/",
    "/settings/company/backup/",
]

created_users = []
results = {"roles": {}, "responsive": {}, "keyboard": {}, "console_errors": [], "failed_reqs": []}

try:
    admin = User.objects.get(username="local_ui_admin")
    crm_c = UserProfile.objects.filter(user=admin).first().company
    admin_sub = Subscription.objects.filter(user=admin, status="active").select_related("plan").first()
    plan = admin_sub.plan if admin_sub else Plan.objects.filter(active=True).first()
    tenant = Tenant.objects.filter(status=Tenant.Status.ACTIVE).first()
    company = Company.objects.filter(tenant=tenant, is_active=True).first() if tenant else None

    role_creds = [("owner", "local_ui_admin", "LocalUIAdmin!2026")]
    for role in ["manager", "accountant", "sales", "inventory", "staff"]:
        uname = f"tmp_24576_{role}"
        pwd = "TmpPass!24576"
        u, _ = User.objects.get_or_create(
            username=uname,
            defaults={"email": f"{uname}@example.com", "role": role},
        )
        u.role = role
        u.set_password(pwd)
        u.save()
        UserProfile.objects.update_or_create(user=u, defaults={"company": crm_c})
        if tenant and company:
            TenantMembership.objects.update_or_create(
                user=u, tenant=tenant, company=company,
                defaults={"is_owner": False, "is_active": True},
            )
        if plan:
            Subscription.objects.update_or_create(
                user=u,
                defaults={
                    "plan": plan,
                    "status": "active",
                    "start_date": timezone.now(),
                    "end_date": timezone.now() + timedelta(days=30),
                },
            )
        created_users.append(u.id)
        role_creds.append((role, uname, pwd))

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        for role, uname, pwd in role_creds:
            ctx = browser.new_context(viewport={"width": 1280, "height": 800})
            pg = ctx.new_page()
            pg.on("console", lambda m: results["console_errors"].append(f"{role}: {m.text}") if m.type == "error" else None)

            pg.goto(f"{BASE}/accounts/login/", wait_until="domcontentloaded")
            pg.locator("input[type=text], input[name=username], input[name=login]").first.fill(uname)
            pg.locator("input[type=password]").first.fill(pwd)
            pg.locator("button[type=submit]").first.click()
            pg.wait_for_load_state("domcontentloaded")

            role_res = {"pages": {}, "nav_count": 0}
            for path in ROUTES:
                r = pg.goto(f"{BASE}{path}", wait_until="domcontentloaded")
                st = r.status if r else None
                nav_cnt = pg.locator("#companySettingsNav a.nav-link").count()
                if nav_cnt > role_res["nav_count"]:
                    role_res["nav_count"] = nav_cnt
                role_res["pages"][path] = st

            # Test backup export & restore POSTs via browser context request
            csrf = pg.evaluate("() => document.cookie.match(/csrftoken=([^;]+)/)?.[1] || ''")
            exp_r = ctx.request.post(f"{BASE}/settings/company/backup/export/", headers={"X-CSRFToken": csrf})
            rst_r = ctx.request.post(f"{BASE}/settings/company/backup/restore/", form={"confirm_restore": "1"}, headers={"X-CSRFToken": csrf})
            role_res["POST_backup_export"] = exp_r.status
            role_res["POST_backup_restore"] = rst_r.status

            if role == "owner":
                pg.goto(f"{BASE}/settings/company/", wait_until="domcontentloaded")
                pg.keyboard.press("Tab")
                results["keyboard"]["tab_focused_tag"] = pg.evaluate("() => document.activeElement?.tagName")
                for w, h in [(1280, 800), (768, 1024), (390, 844)]:
                    pg.set_viewport_size({"width": w, "height": h})
                    results["responsive"][f"{w}x{h}"] = pg.locator("#companySettingsNav").is_visible()

            results["roles"][role] = role_res
            ctx.close()
        browser.close()
finally:
    if created_users:
        Subscription.objects.filter(user_id__in=created_users).delete()
        TenantMembership.objects.filter(user_id__in=created_users).delete()
        UserProfile.objects.filter(user_id__in=created_users).delete()
        User.objects.filter(id__in=created_users).delete()

print(json.dumps(results, indent=2))
