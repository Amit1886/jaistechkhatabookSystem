import os
from django.contrib.auth import get_user_model
from django.contrib.staticfiles.testing import StaticLiveServerTestCase
from playwright.sync_api import sync_playwright

from core_settings.company_views import Branch, Company, Tenant, TenantMembership
from core_settings.models import BranchRoleAssignment


class UserAssignmentUATTests(StaticLiveServerTestCase):
    def test_user_edit_assignment_and_details_playwright(self):
        User = get_user_model()
        admin = User.objects.create_superuser(username="ua_admin", email="ua_admin@example.com", password="Password@123")
        member = User.objects.create_user(username="ua_member", email="ua_member@example.com", password="Password@123")

        tenant_a = Tenant.objects.create(name="UA Tenant A", slug="ua-tenant-a", owner=admin)
        comp_a = Company.objects.create(tenant=tenant_a, name="UA Alpha Corp")
        branch_a = Branch.objects.create(tenant=tenant_a, company=comp_a, name="UA Branch A", is_active=True)

        self.client.force_login(admin)

        # 1. Assign Company A + Branch A + manager role via /billing/users/<id>/edit/
        r_assign = self.client.post(
            f"/billing/users/{member.id}/edit/",
            {"action": "assign_company_branch", "company_id": str(comp_a.id), "branch_id": str(branch_a.id), "branch_role": "manager"},
            HTTP_HOST="127.0.0.1:8080",
        )
        self.assertEqual(r_assign.status_code, 302)
        self.assertTrue(TenantMembership.objects.filter(user=member, company=comp_a, is_active=True).exists())
        self.assertTrue(BranchRoleAssignment.objects.filter(user=member, branch_id=str(branch_a.id), role="manager").exists())

        # 2. Toggle active via /billing/users/<id>/edit/
        r_toggle = self.client.post(
            f"/billing/users/{member.id}/edit/",
            {"action": "toggle_active"},
            HTTP_HOST="127.0.0.1:8080",
        )
        self.assertEqual(r_toggle.status_code, 302)
        member.refresh_from_db()
        self.assertFalse(member.is_active)

        # 3. Playwright Chromium verification of User Details, Edit, Billing Users, Company Users
        session_cookie = self.client.cookies["sessionid"].value
        shot_dir = r"C:\Users\hp\.gemini\antigravity\brain\f1758367-993a-462f-94c5-b0713e14ae09\browser_uat"
        os.makedirs(shot_dir, exist_ok=True)
        page_errors = []

        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            context = browser.new_context(viewport={"width": 1280, "height": 800})
            context.add_cookies([{"name": "sessionid", "value": session_cookie, "url": self.live_server_url}])
            page = context.new_page()
            page.on("pageerror", lambda err: page_errors.append(str(err)))

            r_det = page.goto(f"{self.live_server_url}/billing/users/{member.id}/", wait_until="networkidle")
            self.assertEqual(r_det.status, 200)
            self.assertIn("UA Alpha Corp", page.content())
            self.assertIn("Manager", page.content())
            page.screenshot(path=os.path.join(shot_dir, "user_details.png"), full_page=True)

            for route in [f"/billing/users/{member.id}/edit/", "/billing/users/", "/company/users/"]:
                r = page.goto(f"{self.live_server_url}{route}", wait_until="networkidle")
                self.assertEqual(r.status, 200)

            context.close()
            browser.close()

        self.assertEqual(page_errors, [], f"Page errors: {page_errors}")

        # 4. Cross-tenant / unauthorized user cannot open /billing/users/<member.id>/
        other = User.objects.create_user(username="ua_other", email="ua_other@example.com", password="Password@123")
        self.client.force_login(other)
        r_unauth = self.client.get(f"/billing/users/{member.id}/", HTTP_HOST="127.0.0.1:8080")
        self.assertIn(r_unauth.status_code, (403, 404))

    def test_company_workspace_switching_and_profile_playwright(self):
        User = get_user_model()
        owner_ab = User.objects.create_superuser(username="cw_owner", email="cw_owner@example.com", password="Password@123")
        tenant_a = Tenant.objects.create(name="CW Tenant A", slug="cw-tenant-a", owner=owner_ab)
        tenant_b = Tenant.objects.create(name="CW Tenant B", slug="cw-tenant-b", owner=owner_ab)
        comp_a = Company.objects.create(tenant=tenant_a, name="Alpha Workspace")
        comp_b = Company.objects.create(tenant=tenant_b, name="Beta Workspace")
        TenantMembership.objects.create(user=owner_ab, tenant=tenant_a, company=comp_a, is_owner=True, is_active=True)
        TenantMembership.objects.create(user=owner_ab, tenant=tenant_b, company=comp_b, is_owner=True, is_active=True)

        self.client.force_login(owner_ab)
        session_cookie = self.client.cookies["sessionid"].value
        shot_dir = r"C:\Users\hp\.gemini\antigravity\brain\f1758367-993a-462f-94c5-b0713e14ae09\browser_uat"
        os.makedirs(shot_dir, exist_ok=True)
        page_errors = []

        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            context = browser.new_context(viewport={"width": 1280, "height": 800})
            context.add_cookies([{"name": "sessionid", "value": session_cookie, "url": self.live_server_url}])
            page = context.new_page()
            page.on("pageerror", lambda err: page_errors.append(str(err)))

            r_a = page.goto(f"{self.live_server_url}/company/profile/?company_id={comp_a.id}", wait_until="networkidle")
            self.assertEqual(r_a.status, 200)
            self.assertIn("Alpha Workspace", page.content())
            page.screenshot(path=os.path.join(shot_dir, "company_a_profile.png"), full_page=True)

            r_b = page.goto(f"{self.live_server_url}/company/profile/?company_id={comp_b.id}", wait_until="networkidle")
            self.assertEqual(r_b.status, 200)
            self.assertIn("Beta Workspace", page.content())
            page.screenshot(path=os.path.join(shot_dir, "company_b_profile.png"), full_page=True)

            r_aud = page.goto(f"{self.live_server_url}/reports/audit-trail/", wait_until="networkidle")
            self.assertEqual(r_aud.status, 200)

            context.close()
            browser.close()

        self.assertEqual(page_errors, [], f"Page errors: {page_errors}")
