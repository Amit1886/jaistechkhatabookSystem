import json
import subprocess
import sys
from playwright.sync_api import sync_playwright


def db(c):
    return subprocess.check_output(
        [
            sys.executable,
            "-c",
            f"import os,json,django;os.environ['DJANGO_SETTINGS_MODULE']='khatapro.local_ui_test_settings';django.setup();{c}",
        ],
        text=True,
    ).strip()


s = json.loads(
    db(
        "from apps.platform.identity.models import Tenant,Company,Branch\n"
        "t=Tenant.objects.create(name='T24630',slug='t24630',status=Tenant.Status.ACTIVE)\n"
        "c=Company.objects.create(tenant=t,name='C24630',is_active=True)\n"
        "br=Branch.objects.create(tenant=t,company=c,name='E2E_24630',code='B24630',is_active=True)\n"
        "print(json.dumps({'bid':str(br.id),'cid':str(c.id),'tid':str(t.id)}))"
    )
)

out = {"console_errors": [], "failed_reqs": []}
try:
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True)
        ctx = b.new_context(viewport={"width": 1280, "height": 800})
        pg = ctx.new_page()
        pg.on("console", lambda m: out["console_errors"].append(m.text) if m.type == "error" else None)
        pg.on("response", lambda r: out["failed_reqs"].append((r.url, r.status)) if r.status >= 400 else None)

        pg.goto("http://127.0.0.1:8766/accounts/login/", wait_until="domcontentloaded")
        pg.locator("input[type=text],input[name=username],input[name=login]").first.fill("local_ui_admin")
        pg.locator("input[type=password]").first.fill("LocalUIAdmin!2026")
        pg.locator("button[type=submit]").first.click()
        pg.wait_for_load_state("domcontentloaded")

        pg.goto("http://127.0.0.1:8766/billing/users/5/edit/", wait_until="domcontentloaded")
        pg.locator('[data-bs-target="#pane-access"]').first.click()
        pg.wait_for_timeout(300)

        # 1. Create Manager
        pg.select_option("#branchSelect", s["bid"])
        pg.select_option("#branchRoleSelect", "manager")
        pg.locator("#btnBranchAssign").click()
        pg.wait_for_load_state("domcontentloaded")
        pg.locator('[data-bs-target="#pane-access"]').first.click()
        pg.wait_for_timeout(300)
        out["rows_after_assign"] = pg.locator(".btn-branch-revoke").count()
        out["db_after_assign"] = db(
            f"from core_settings.models import BranchRoleAssignment; print(BranchRoleAssignment.objects.filter(user_id=5,branch_id='{s['bid']}').values_list('role',flat=True).first())"
        )
        pg.screenshot(path=r"C:\Users\hp\.gemini\antigravity\brain\f1758367-993a-462f-94c5-b0713e14ae09\user_access_24630_branch_manager.png", full_page=False)

        # 2. Update Accountant (handle Select2 if initialized)
        if pg.locator("#branchSelect").is_visible():
            pg.select_option("#branchSelect", s["bid"])
        else:
            pg.locator("#branchSelect + .select2-container .select2-selection").click()
            pg.locator(".select2-results__option:has-text('E2E_24630')").first.click()
        pg.select_option("#branchRoleSelect", "accountant")
        pg.locator("#btnBranchAssign").click()
        pg.wait_for_load_state("domcontentloaded")
        pg.locator('[data-bs-target="#pane-access"]').first.click()
        pg.wait_for_timeout(300)
        out["db_after_update"] = db(
            f"from core_settings.models import BranchRoleAssignment; print(BranchRoleAssignment.objects.filter(user_id=5,branch_id='{s['bid']}').values_list('role',flat=True).first())"
        )
        pg.screenshot(path=r"C:\Users\hp\.gemini\antigravity\brain\f1758367-993a-462f-94c5-b0713e14ae09\user_access_24630_branch_accountant.png", full_page=False)

        # 3. Revoke
        if out["rows_after_assign"] > 0:
            pg.locator(".btn-branch-revoke").first.click()
            pg.wait_for_timeout(1500)
            pg.reload(wait_until="domcontentloaded")
            pg.locator('[data-bs-target="#pane-access"]').first.click()
            pg.wait_for_timeout(300)
            out["rows_after_revoke"] = pg.locator(".btn-branch-revoke").count()
            out["db_after_revoke"] = db(
                f"from core_settings.models import BranchRoleAssignment; print(BranchRoleAssignment.objects.filter(user_id=5,branch_id='{s['bid']}').exists())"
            )
            pg.screenshot(path=r"C:\Users\hp\.gemini\antigravity\brain\f1758367-993a-462f-94c5-b0713e14ae09\user_access_24630_branch_revoked.png", full_page=False)

        b.close()
finally:
    db(
        f"from apps.platform.identity.models import Tenant,Company,Branch; "
        f"from core_settings.models import BranchRoleAssignment; "
        f"BranchRoleAssignment.objects.filter(branch_id='{s['bid']}').delete(); "
        f"Branch.objects.filter(id='{s['bid']}').delete(); "
        f"Company.objects.filter(id='{s['cid']}').delete(); "
        f"Tenant.objects.filter(id='{s['tid']}').delete()"
    )

print(json.dumps(out, indent=2))
