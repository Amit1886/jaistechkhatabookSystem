import json
import subprocess
import sys
from playwright.sync_api import sync_playwright


def db(code):
    cmd = [
        sys.executable,
        "-c",
        f"import os, json, django; os.environ['DJANGO_SETTINGS_MODULE']='khatapro.local_ui_test_settings'; django.setup(); {code}",
    ]
    return subprocess.check_output(cmd, text=True).strip()


setup = json.loads(
    db(
        "from apps.platform.identity.models import Tenant, Company, Branch\n"
        "br=Branch.objects.filter(is_active=True).first()\n"
        "created=False\n"
        "if not br:\n"
        "  t=Tenant.objects.create(name='T24627', slug='t24627', status=Tenant.Status.ACTIVE)\n"
        "  c=Company.objects.create(tenant=t, name='C24627', is_active=True)\n"
        "  br=Branch.objects.create(tenant=t, company=c, name='E2E Branch 24627', code='B24627', is_active=True)\n"
        "  created=True\n"
        "print(json.dumps({'branch_id': str(br.id), 'created': created}))"
    )
)

out = {"console_errors": [], "failed_reqs": [], "responsive": {}}
try:
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True)
        ctx = b.new_context(viewport={"width": 1280, "height": 800})
        pg = ctx.new_page()
        pg.on("console", lambda m: out["console_errors"].append(m.text) if m.type == "error" else None)
        pg.on("response", lambda r: out["failed_reqs"].append((r.url, r.status)) if r.status >= 400 else None)

        pg.goto("http://127.0.0.1:8766/accounts/login/", wait_until="domcontentloaded")
        pg.locator("input[type=text], input[name=username], input[name=login]").first.fill("local_ui_admin")
        pg.locator("input[type=password]").first.fill("LocalUIAdmin!2026")
        pg.locator("button[type=submit]").first.click()
        pg.wait_for_load_state("domcontentloaded")

        pg.goto("http://127.0.0.1:8766/billing/users/5/edit/", wait_until="domcontentloaded")
        pg.locator('[data-bs-target="#pane-access"]').first.click()
        pg.wait_for_timeout(300)

        # 1. Assign Manager
        pg.select_option("#branchSelect", setup["branch_id"])
        pg.select_option("#branchRoleSelect", "manager")
        with pg.expect_response(lambda r: "/billing/users/5/edit/" in r.url and r.request.method == "POST") as r1:
            pg.locator("#btnBranchAssign").click()
        out["assign_status"] = r1.value.status
        pg.wait_for_load_state("domcontentloaded")
        pg.locator('[data-bs-target="#pane-access"]').first.click()
        pg.wait_for_timeout(300)
        out["after_assign_db"] = db(
            f"from core_settings.models import BranchRoleAssignment; print(BranchRoleAssignment.objects.filter(user_id=5, branch_id='{setup['branch_id']}').values_list('role', flat=True).first())"
        )
        pg.screenshot(path=r"C:\Users\hp\.gemini\antigravity\brain\f1758367-993a-462f-94c5-b0713e14ae09\user_access_24627_branch_desktop.png", full_page=False)

        # 2. Update to Accountant
        pg.select_option("#branchSelect", setup["branch_id"])
        pg.select_option("#branchRoleSelect", "accountant")
        with pg.expect_response(lambda r: "/billing/users/5/edit/" in r.url and r.request.method == "POST") as r2:
            pg.locator("#btnBranchAssign").click()
        out["update_status"] = r2.value.status
        pg.wait_for_load_state("domcontentloaded")
        pg.locator('[data-bs-target="#pane-access"]').first.click()
        pg.wait_for_timeout(300)
        out["after_update_db"] = db(
            f"from core_settings.models import BranchRoleAssignment; print(BranchRoleAssignment.objects.filter(user_id=5, branch_id='{setup['branch_id']}').values_list('role', flat=True).first())"
        )

        # 3. Revoke
        with pg.expect_response(lambda r: "/billing/users/5/edit/" in r.url and r.request.method == "POST") as r3:
            pg.locator(f'tr[data-branch-row="{setup["branch_id"]}"] .btn-branch-revoke').first.click()
        out["revoke_status"] = r3.value.status
        pg.wait_for_load_state("domcontentloaded")
        pg.locator('[data-bs-target="#pane-access"]').first.click()
        pg.wait_for_timeout(300)
        out["after_revoke_db"] = db(
            f"from core_settings.models import BranchRoleAssignment; print(BranchRoleAssignment.objects.filter(user_id=5, branch_id='{setup['branch_id']}').exists())"
        )
        pg.screenshot(path=r"C:\Users\hp\.gemini\antigravity\brain\f1758367-993a-462f-94c5-b0713e14ae09\user_access_24627_branch_revoked.png", full_page=False)

        for w, h in [(1280, 800), (768, 1024), (390, 844)]:
            pg.set_viewport_size({"width": w, "height": h})
            ov = pg.evaluate("() => document.documentElement.scrollWidth <= window.innerWidth")
            out["responsive"][f"{w}x{h}"] = {"visible": pg.locator("#branchAccessSection").is_visible(), "no_overflow": ov}
        pg.screenshot(path=r"C:\Users\hp\.gemini\antigravity\brain\f1758367-993a-462f-94c5-b0713e14ae09\user_access_24627_branch_mobile.png", full_page=False)
        b.close()
finally:
    if setup.get("created"):
        db(
            f"from apps.platform.identity.models import Tenant, Company, Branch; "
            f"br=Branch.objects.filter(id={setup['branch_id']}).first(); "
            f"t=br.tenant if br else None; c=br.company if br else None; "
            f"Branch.objects.filter(id={setup['branch_id']}).delete(); "
            f"Company.objects.filter(id=c.id).delete() if c else None; "
            f"Tenant.objects.filter(id=t.id).delete() if t else None"
        )

print(json.dumps(out, indent=2))
