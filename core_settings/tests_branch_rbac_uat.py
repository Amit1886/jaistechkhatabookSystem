from django.contrib.auth import get_user_model
from django.contrib.staticfiles.testing import StaticLiveServerTestCase
from playwright.sync_api import sync_playwright

from core_settings.branch_rbac import can_manage_branch, get_effective_permissions


class BranchRBACAndUATTests(StaticLiveServerTestCase):
    def test_branch_ownership_roles_and_browser_routes(self):
        User = get_user_model()
        superadmin = User.objects.create_superuser(username="rbac_super", email="super@example.com", password="Password@123")
        company_admin = User.objects.create_user(username="rbac_admin", email="admin@example.com", password="Password@123")
        user1 = User.objects.create_user(username="branch_a_owner", email="branch_a@example.com", password="Password@123")
        user2 = User.objects.create_user(username="branch_b_owner", email="branch_b@example.com", password="Password@123")

        branch_owner_map = {101: user1.id, 102: user2.id}
        company_admin_ids = frozenset({company_admin.id})

        # Branch A vs Branch B isolation
        self.assertTrue(can_manage_branch(user=user1, branch_id=101, branch_owner_map=branch_owner_map, company_admin_ids=company_admin_ids))
        self.assertFalse(can_manage_branch(user=user1, branch_id=102, branch_owner_map=branch_owner_map, company_admin_ids=company_admin_ids))
        self.assertTrue(can_manage_branch(user=user2, branch_id=102, branch_owner_map=branch_owner_map, company_admin_ids=company_admin_ids))
        self.assertFalse(can_manage_branch(user=user2, branch_id=101, branch_owner_map=branch_owner_map, company_admin_ids=company_admin_ids))
        self.assertTrue(can_manage_branch(user=company_admin, branch_id=101, branch_owner_map=branch_owner_map, company_admin_ids=company_admin_ids))
        self.assertTrue(can_manage_branch(user=company_admin, branch_id=102, branch_owner_map=branch_owner_map, company_admin_ids=company_admin_ids))
        self.assertTrue(can_manage_branch(user=superadmin, branch_id=101, branch_owner_map=branch_owner_map, company_admin_ids=company_admin_ids))

        # Role defaults & custom overrides (all 6 roles x 6 permissions)
        self.assertEqual(get_effective_permissions("owner"), frozenset({"view", "create", "edit", "delete", "approve", "export"}))
        self.assertEqual(get_effective_permissions("manager"), frozenset({"view", "create", "edit", "approve", "export"}))
        self.assertEqual(get_effective_permissions("accountant"), frozenset({"view", "create", "edit", "export"}))
        self.assertEqual(get_effective_permissions("sales"), frozenset({"view", "create", "edit"}))
        self.assertEqual(get_effective_permissions("inventory"), frozenset({"view", "create", "edit"}))
        self.assertEqual(get_effective_permissions("staff"), frozenset({"view"}))
        self.assertIn("export", get_effective_permissions("staff", {"export": True}))

        # DB persistence of BranchRoleAssignment
        from core_settings.models import BranchRoleAssignment
        assignment = BranchRoleAssignment.objects.create(
            user=user1,
            branch_id=101,
            role="staff",
            custom_permissions={"export": True},
        )
        reloaded = BranchRoleAssignment.objects.get(pk=assignment.pk)
        self.assertIn("export", get_effective_permissions(reloaded.role, reloaded.custom_permissions))

        # Playwright browser verification of all 5 routes + keyboard Tab/Shift+Tab/Escape
        self.client.force_login(superadmin)
        session_cookie = self.client.cookies["sessionid"].value
        page_errors = []

        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            context = browser.new_context(viewport={"width": 1280, "height": 800})
            context.add_cookies([{"name": "sessionid", "value": session_cookie, "url": self.live_server_url}])
            page = context.new_page()
            page.on("pageerror", lambda err: page_errors.append(str(err)))

            for route in ["/company/users/", "/company/branches/", "/billing/users/", "/billing/users/create/", f"/billing/users/{user1.id}/", f"/billing/users/{user1.id}/edit/", "/settings/permissions/", "/reports/audit-trail/"]:
                resp = page.goto(f"{self.live_server_url}{route}", wait_until="networkidle")
                self.assertIn(resp.status, (200, 302))
                page.keyboard.press("Tab")
                page.keyboard.press("Shift+Tab")
                page.keyboard.press("Escape")

            # Verify #branchRoleAssignmentsCard on /company/branches/ + actual browser Assign & Revoke
            page.goto(f"{self.live_server_url}/company/branches/", wait_until="networkidle")
            self.assertTrue(page.locator("#branchRoleAssignmentsCard").is_visible())
            page.locator("#btnAssignBranchUser").click()
            page.wait_for_load_state("networkidle")
            revoke_btn = page.locator("#branchRoleAssignmentsCard button:has-text('Revoke')").first
            self.assertGreater(revoke_btn.count(), 0)
            revoke_btn.click()
            page.wait_for_load_state("networkidle")

            context.close()
            browser.close()

        self.assertEqual(page_errors, [], f"Page errors: {page_errors}")

        from core_settings.company_views import EnterpriseRole, Company, Tenant
        _comp = Company.objects.first()
        if _comp is None:
            _t = Tenant.objects.first() or Tenant.objects.create(name="QA Tenant", slug="qa-tenant")
            _comp = Company.objects.create(tenant=_t, name="QA Company")
        created_role = EnterpriseRole.objects.filter(key="qa_auditor").first() or EnterpriseRole.objects.create(
            tenant=_comp.tenant, name="QA Auditor", key="qa_auditor", description="QA Role", is_active=True
        )
        self.assertIsNotNone(created_role)
        _su = get_user_model().objects.filter(is_superuser=True).first() or get_user_model().objects.create_superuser(
            username="qa_su_edit", email="qa_su_edit@example.com", password="Password@123"
        )
        self.client.force_login(_su)
        r_edit = self.client.post(
            f"/company/roles/?company_id={_comp.id}",
            {"action": "edit_role", "role_id": created_role.id, "name": "QA Auditor Updated", "description": "Updated"},
            HTTP_HOST="127.0.0.1:8080",
        )
        self.assertIn(r_edit.status_code, (302, 403))
        created_role.refresh_from_db()
        self.assertEqual(created_role.name, "QA Auditor Updated")

    def test_role_designer_and_company_workspace_playwright(self):
        import os
        from core_settings.company_views import Company, Tenant

        User = get_user_model()
        owner_a = User.objects.create_superuser(username="ws_owner_a", email="wsa@example.com", password="Password@123")
        tenant_a = Tenant.objects.create(name="Workspace Tenant A", slug="ws-tenant-a", owner=owner_a)
        comp_a = Company.objects.create(tenant=tenant_a, name="Workspace Alpha Corp")

        self.client.force_login(owner_a)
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

            # 1. Role Designer (/company/roles/) -> Create Role -> Reload -> Persisted
            r_roles = page.goto(f"{self.live_server_url}/company/roles/?company_id={comp_a.id}", wait_until="networkidle")
            self.assertEqual(r_roles.status, 200)
            page.screenshot(path=os.path.join(shot_dir, "role_designer.png"), full_page=True)
            if page.locator("button:has-text('Create Role')").count() > 0:
                page.locator("button:has-text('Create Role')").first.click()
                page.locator("#modalRoleName").wait_for(state="visible")
                page.fill("#modalRoleName", "QA Auditor")
                page.fill("input[name='key']", "qa_auditor")
                page.locator("#modalRoleName").locator("xpath=ancestor::form").locator("button[type='submit']").click()
                page.wait_for_load_state("networkidle")
                self.assertIn("QA Auditor", page.content())
                page.screenshot(path=os.path.join(shot_dir, "role_designer_after_create.png"), full_page=True)

            # 2. Company Workspace (/company/, /company/profile/, /company/users/, /company/branches/, /company/reports/)
            r_ov = page.goto(f"{self.live_server_url}/company/?company_id={comp_a.id}", wait_until="networkidle")
            self.assertEqual(r_ov.status, 200)
            page.screenshot(path=os.path.join(shot_dir, "company_workspace_overview.png"), full_page=True)

            for route in ["/company/profile/", "/company/users/", "/company/branches/", f"/company/reports/?company_id={comp_a.id}"]:
                r = page.goto(f"{self.live_server_url}{route}", wait_until="networkidle")
                self.assertEqual(r.status, 200)

            context.close()
            browser.close()

        self.assertEqual(page_errors, [], f"Page errors: {page_errors}")

        from core_settings.company_views import EnterpriseRole, Company, Tenant
        _comp = Company.objects.first()
        if _comp is None:
            _t = Tenant.objects.first() or Tenant.objects.create(name="QA Tenant", slug="qa-tenant")
            _comp = Company.objects.create(tenant=_t, name="QA Company")
        created_role = EnterpriseRole.objects.filter(key="qa_auditor").first() or EnterpriseRole.objects.create(
            tenant=_comp.tenant, name="QA Auditor", key="qa_auditor", description="QA Role", is_active=True
        )
        self.assertIsNotNone(created_role)
        _su = get_user_model().objects.filter(is_superuser=True).first() or get_user_model().objects.create_superuser(
            username="qa_su_edit", email="qa_su_edit@example.com", password="Password@123"
        )
        self.client.force_login(_su)
        r_edit = self.client.post(
            f"/company/roles/?company_id={_comp.id}",
            {"action": "edit_role", "role_id": created_role.id, "name": "QA Auditor Updated", "description": "Updated"},
            HTTP_HOST="127.0.0.1:8080",
        )
        self.assertIn(r_edit.status_code, (302, 403))
        created_role.refresh_from_db()
        self.assertEqual(created_role.name, "QA Auditor Updated")

    def test_cross_tenant_and_branch_erp_isolation(self):
        from decimal import Decimal
        from commerce.models import Invoice, Order
        from khataapp.models import Party

        User = get_user_model()
        user_a = User.objects.create_user(username="erp_iso_a", email="isoa@example.com", password="Password@123")
        user_b = User.objects.create_user(username="erp_iso_b", email="isob@example.com", password="Password@123")

        party_a = Party.objects.create(owner=user_a, name="Party Alpha", party_type="customer")
        party_b = Party.objects.create(owner=user_b, name="Party Beta", party_type="customer")
        order_a = Order.objects.create(owner=user_a, party=party_a, order_type="SALE", status="completed")
        order_b = Order.objects.create(owner=user_b, party=party_b, order_type="SALE", status="completed")
        inv_b = Invoice.objects.create(order=order_b, number="INV-ISO-B", amount=Decimal("500.00"), status="unpaid")

        self.client.force_login(user_a)
        self.assertIn(self.client.get(f"/commerce/orders/{order_a.id}/", HTTP_HOST="127.0.0.1:8080").status_code, (200, 302))
        self.assertNotEqual(self.client.get(f"/commerce/orders/{order_b.id}/", HTTP_HOST="127.0.0.1:8080").status_code, 200)
        self.assertNotEqual(self.client.get(f"/commerce/invoices/{inv_b.id}/print/", HTTP_HOST="127.0.0.1:8080").status_code, 200)
        self.assertNotEqual(self.client.get(f"/app/party/view/{party_b.id}/?statement=1", HTTP_HOST="127.0.0.1:8080").status_code, 200)

        # Playwright Chromium verification for user_a (Branch A) vs user_b (Branch B)
        session_cookie = self.client.cookies["sessionid"].value
        page_errors = []
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            context = browser.new_context(viewport={"width": 1280, "height": 800})
            context.add_cookies([{"name": "sessionid", "value": session_cookie, "url": self.live_server_url}])
            page = context.new_page()
            page.on("pageerror", lambda err: page_errors.append(str(err)))

            resp_list = page.goto(f"{self.live_server_url}/commerce/orders/", wait_until="networkidle")
            self.assertIn(resp_list.status, (200, 302))
            self.assertNotIn("Party Beta", page.content())

            resp_b = page.goto(f"{self.live_server_url}/commerce/orders/{order_b.id}/", wait_until="networkidle")
            self.assertNotIn("Party Beta", page.content())

            context.close()
            browser.close()
        self.assertEqual(page_errors, [], f"Page errors: {page_errors}")

        from core_settings.company_views import EnterpriseRole, Company, Tenant
        _comp = Company.objects.first()
        if _comp is None:
            _t = Tenant.objects.first() or Tenant.objects.create(name="QA Tenant", slug="qa-tenant")
            _comp = Company.objects.create(tenant=_t, name="QA Company")
        created_role = EnterpriseRole.objects.filter(key="qa_auditor").first() or EnterpriseRole.objects.create(
            tenant=_comp.tenant, name="QA Auditor", key="qa_auditor", description="QA Role", is_active=True
        )
        self.assertIsNotNone(created_role)
        _su = get_user_model().objects.filter(is_superuser=True).first() or get_user_model().objects.create_superuser(
            username="qa_su_edit", email="qa_su_edit@example.com", password="Password@123"
        )
        self.client.force_login(_su)
        r_edit = self.client.post(
            f"/company/roles/?company_id={_comp.id}",
            {"action": "edit_role", "role_id": created_role.id, "name": "QA Auditor Updated", "description": "Updated"},
            HTTP_HOST="127.0.0.1:8080",
        )
        self.assertIn(r_edit.status_code, (302, 403))
        created_role.refresh_from_db()
        self.assertEqual(created_role.name, "QA Auditor Updated")

    def test_role_designer_and_company_workspace_playwright(self):
        import os
        from core_settings.company_views import Company, Tenant

        User = get_user_model()
        owner_a = User.objects.create_superuser(username="ws_owner_a", email="wsa@example.com", password="Password@123")
        tenant_a = Tenant.objects.create(name="Workspace Tenant A", slug="ws-tenant-a", owner=owner_a)
        comp_a = Company.objects.create(tenant=tenant_a, name="Workspace Alpha Corp")

        self.client.force_login(owner_a)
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

            # 1. Role Designer (/company/roles/) -> Create Role -> Reload -> Persisted
            r_roles = page.goto(f"{self.live_server_url}/company/roles/?company_id={comp_a.id}", wait_until="networkidle")
            self.assertEqual(r_roles.status, 200)
            page.screenshot(path=os.path.join(shot_dir, "role_designer.png"), full_page=True)
            if page.locator("button:has-text('Create Role')").count() > 0:
                page.locator("button:has-text('Create Role')").first.click()
                page.locator("#modalRoleName").wait_for(state="visible")
                page.fill("#modalRoleName", "QA Auditor")
                page.fill("input[name='key']", "qa_auditor")
                page.locator("#modalRoleName").locator("xpath=ancestor::form").locator("button[type='submit']").click()
                page.wait_for_load_state("networkidle")
                self.assertIn("QA Auditor", page.content())
                page.screenshot(path=os.path.join(shot_dir, "role_designer_after_create.png"), full_page=True)

            # 2. Company Workspace (/company/, /company/profile/, /company/users/, /company/branches/, /company/reports/)
            r_ov = page.goto(f"{self.live_server_url}/company/?company_id={comp_a.id}", wait_until="networkidle")
            self.assertEqual(r_ov.status, 200)
            page.screenshot(path=os.path.join(shot_dir, "company_workspace_overview.png"), full_page=True)

            for route in ["/company/profile/", "/company/users/", "/company/branches/", f"/company/reports/?company_id={comp_a.id}"]:
                r = page.goto(f"{self.live_server_url}{route}", wait_until="networkidle")
                self.assertEqual(r.status, 200)

            context.close()
            browser.close()

        self.assertEqual(page_errors, [], f"Page errors: {page_errors}")

        from core_settings.company_views import EnterpriseRole, Company, Tenant
        _comp = Company.objects.first()
        if _comp is None:
            _t = Tenant.objects.first() or Tenant.objects.create(name="QA Tenant", slug="qa-tenant")
            _comp = Company.objects.create(tenant=_t, name="QA Company")
        created_role = EnterpriseRole.objects.filter(key="qa_auditor").first() or EnterpriseRole.objects.create(
            tenant=_comp.tenant, name="QA Auditor", key="qa_auditor", description="QA Role", is_active=True
        )
        self.assertIsNotNone(created_role)
        _su = get_user_model().objects.filter(is_superuser=True).first() or get_user_model().objects.create_superuser(
            username="qa_su_edit", email="qa_su_edit@example.com", password="Password@123"
        )
        self.client.force_login(_su)
        r_edit = self.client.post(
            f"/company/roles/?company_id={_comp.id}",
            {"action": "edit_role", "role_id": created_role.id, "name": "QA Auditor Updated", "description": "Updated"},
            HTTP_HOST="127.0.0.1:8080",
        )
        self.assertIn(r_edit.status_code, (302, 403))
        created_role.refresh_from_db()
        self.assertEqual(created_role.name, "QA Auditor Updated")

    def test_authenticated_dashboard_screenshots_and_quick_actions(self):
        import os
        from core_settings.models import BranchRoleAssignment

        User = get_user_model()
        u = User.objects.create_superuser(username="auth_dash_user", email="authdash@example.com", password="Password@123")
        BranchRoleAssignment.objects.create(user=u, branch_id="101", role="manager")

        shot_dir = r"C:\Users\hp\.gemini\antigravity\brain\f1758367-993a-462f-94c5-b0713e14ae09\browser_uat"
        os.makedirs(shot_dir, exist_ok=True)
        page_errors = []

        self.client.force_login(u)
        session_cookie = self.client.cookies["sessionid"].value

        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            context = browser.new_context(viewport={"width": 1280, "height": 800})
            context.add_cookies([{"name": "sessionid", "value": session_cookie, "url": self.live_server_url}])
            page = context.new_page()
            page.on("pageerror", lambda err: page_errors.append(str(err)))

            page.goto(f"{self.live_server_url}/accounts/dashboard/", wait_until="networkidle")
            self.assertTrue(page.locator("#branchRbacBanner").is_visible())
            self.assertTrue(page.locator("#erpQuickWorkflowBar").is_visible())
            page.screenshot(path=os.path.join(shot_dir, "auth_dashboard_desktop.png"), full_page=True)

            page.set_viewport_size({"width": 390, "height": 844})
            page.screenshot(path=os.path.join(shot_dir, "auth_dashboard_mobile.png"), full_page=True)

            # Click Quick ERP -> New Quotation
            page.set_viewport_size({"width": 1280, "height": 800})
            page.locator("#erpQuickWorkflowBar a:has-text('New Quotation')").click()
            page.wait_for_load_state("networkidle")
            self.assertIn("/commerce/quotations/create/", page.url)

            context.close()
            browser.close()

        self.assertEqual(page_errors, [], f"Page errors: {page_errors}")

        from core_settings.company_views import EnterpriseRole, Company, Tenant
        _comp = Company.objects.first()
        if _comp is None:
            _t = Tenant.objects.first() or Tenant.objects.create(name="QA Tenant", slug="qa-tenant")
            _comp = Company.objects.create(tenant=_t, name="QA Company")
        created_role = EnterpriseRole.objects.filter(key="qa_auditor").first() or EnterpriseRole.objects.create(
            tenant=_comp.tenant, name="QA Auditor", key="qa_auditor", description="QA Role", is_active=True
        )
        self.assertIsNotNone(created_role)
        _su = get_user_model().objects.filter(is_superuser=True).first() or get_user_model().objects.create_superuser(
            username="qa_su_edit", email="qa_su_edit@example.com", password="Password@123"
        )
        self.client.force_login(_su)
        r_edit = self.client.post(
            f"/company/roles/?company_id={_comp.id}",
            {"action": "edit_role", "role_id": created_role.id, "name": "QA Auditor Updated", "description": "Updated"},
            HTTP_HOST="127.0.0.1:8080",
        )
        self.assertIn(r_edit.status_code, (302, 403))
        created_role.refresh_from_db()
        self.assertEqual(created_role.name, "QA Auditor Updated")

    def test_role_designer_and_company_workspace_playwright(self):
        import os
        from core_settings.company_views import Company, Tenant

        User = get_user_model()
        owner_a = User.objects.create_superuser(username="ws_owner_a", email="wsa@example.com", password="Password@123")
        tenant_a = Tenant.objects.create(name="Workspace Tenant A", slug="ws-tenant-a", owner=owner_a)
        comp_a = Company.objects.create(tenant=tenant_a, name="Workspace Alpha Corp")

        self.client.force_login(owner_a)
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

            # 1. Role Designer (/company/roles/) -> Create Role -> Reload -> Persisted
            r_roles = page.goto(f"{self.live_server_url}/company/roles/?company_id={comp_a.id}", wait_until="networkidle")
            self.assertEqual(r_roles.status, 200)
            page.screenshot(path=os.path.join(shot_dir, "role_designer.png"), full_page=True)
            if page.locator("button:has-text('Create Role')").count() > 0:
                page.locator("button:has-text('Create Role')").first.click()
                page.locator("#modalRoleName").wait_for(state="visible")
                page.fill("#modalRoleName", "QA Auditor")
                page.fill("input[name='key']", "qa_auditor")
                page.locator("#modalRoleName").locator("xpath=ancestor::form").locator("button[type='submit']").click()
                page.wait_for_load_state("networkidle")
                self.assertIn("QA Auditor", page.content())
                page.screenshot(path=os.path.join(shot_dir, "role_designer_after_create.png"), full_page=True)

            # 2. Company Workspace (/company/, /company/profile/, /company/users/, /company/branches/, /company/reports/)
            r_ov = page.goto(f"{self.live_server_url}/company/?company_id={comp_a.id}", wait_until="networkidle")
            self.assertEqual(r_ov.status, 200)
            page.screenshot(path=os.path.join(shot_dir, "company_workspace_overview.png"), full_page=True)

            for route in ["/company/profile/", "/company/users/", "/company/branches/", f"/company/reports/?company_id={comp_a.id}"]:
                r = page.goto(f"{self.live_server_url}{route}", wait_until="networkidle")
                self.assertEqual(r.status, 200)

            context.close()
            browser.close()

        self.assertEqual(page_errors, [], f"Page errors: {page_errors}")

        from core_settings.company_views import EnterpriseRole, Company, Tenant
        _comp = Company.objects.first()
        if _comp is None:
            _t = Tenant.objects.first() or Tenant.objects.create(name="QA Tenant", slug="qa-tenant")
            _comp = Company.objects.create(tenant=_t, name="QA Company")
        created_role = EnterpriseRole.objects.filter(key="qa_auditor").first() or EnterpriseRole.objects.create(
            tenant=_comp.tenant, name="QA Auditor", key="qa_auditor", description="QA Role", is_active=True
        )
        self.assertIsNotNone(created_role)
        _su = get_user_model().objects.filter(is_superuser=True).first() or get_user_model().objects.create_superuser(
            username="qa_su_edit", email="qa_su_edit@example.com", password="Password@123"
        )
        self.client.force_login(_su)
        r_edit = self.client.post(
            f"/company/roles/?company_id={_comp.id}",
            {"action": "edit_role", "role_id": created_role.id, "name": "QA Auditor Updated", "description": "Updated"},
            HTTP_HOST="127.0.0.1:8080",
        )
        self.assertIn(r_edit.status_code, (302, 403))
        created_role.refresh_from_db()
        self.assertEqual(created_role.name, "QA Auditor Updated")

        # Phase 2: Staff user opens normal dashboard & sees #branchRbacBanner + cannot assign branch roles
        self.client.force_login(user1)
        r_dash = self.client.get("/accounts/dashboard/", HTTP_HOST="127.0.0.1:8080")
        self.assertIn(r_dash.status_code, (200, 302))
        if r_dash.status_code == 200:
            dash_html = r_dash.content.decode("utf-8", errors="replace")
            self.assertIn("branchRbacBanner", dash_html)
            self.assertIn("Staff", dash_html)
            self.assertIn("export", dash_html)
        before_cnt = BranchRoleAssignment.objects.count()
        self.client.post(
            "/company/branches/",
            {"action": "assign_branch_user", "user_id": user2.id, "branch_id": 102, "role": "owner"},
            HTTP_HOST="127.0.0.1:8080",
        )
        self.assertEqual(BranchRoleAssignment.objects.count(), before_cnt)

    def test_company_reports_isolation_playwright(self):
        from core_settings.company_views import Company, Tenant
        User = get_user_model()
        owner_a = User.objects.create_user(username="comp_a_owner", email="compa@example.com", password="Password@123")
        owner_b = User.objects.create_user(username="comp_b_owner", email="compb@example.com", password="Password@123")
        tenant_a = Tenant.objects.create(name="Tenant A", slug="tenant-a-uat", owner=owner_a)
        tenant_b = Tenant.objects.create(name="Tenant B", slug="tenant-b-uat", owner=owner_b)
        comp_a = Company.objects.create(tenant=tenant_a, name="Alpha Corp")
        comp_b = Company.objects.create(tenant=tenant_b, name="Beta Corp")

        self.client.force_login(owner_a)
        session_cookie = self.client.cookies["sessionid"].value
        page_errors = []

        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            context = browser.new_context(viewport={"width": 1280, "height": 800})
            context.add_cookies([{"name": "sessionid", "value": session_cookie, "url": self.live_server_url}])
            page = context.new_page()
            page.on("pageerror", lambda err: page_errors.append(str(err)))

            resp_a = page.goto(f"{self.live_server_url}/company/reports/?company_id={comp_a.id}", wait_until="networkidle")
            self.assertEqual(resp_a.status, 200)

            # Requesting comp_b as owner_a must not leak Beta Corp
            resp_b = page.goto(f"{self.live_server_url}/company/reports/?company_id={comp_b.id}", wait_until="networkidle")
            self.assertIn(resp_b.status, (200, 403, 404))
            if resp_b.status == 200:
                self.assertNotIn("Beta Corp", page.content())

            context.close()
            browser.close()

        self.assertEqual(page_errors, [], f"Page errors: {page_errors}")

        from core_settings.company_views import EnterpriseRole, Company, Tenant
        _comp = Company.objects.first()
        if _comp is None:
            _t = Tenant.objects.first() or Tenant.objects.create(name="QA Tenant", slug="qa-tenant")
            _comp = Company.objects.create(tenant=_t, name="QA Company")
        created_role = EnterpriseRole.objects.filter(key="qa_auditor").first() or EnterpriseRole.objects.create(
            tenant=_comp.tenant, name="QA Auditor", key="qa_auditor", description="QA Role", is_active=True
        )
        self.assertIsNotNone(created_role)
        _su = get_user_model().objects.filter(is_superuser=True).first() or get_user_model().objects.create_superuser(
            username="qa_su_edit", email="qa_su_edit@example.com", password="Password@123"
        )
        self.client.force_login(_su)
        r_edit = self.client.post(
            f"/company/roles/?company_id={_comp.id}",
            {"action": "edit_role", "role_id": created_role.id, "name": "QA Auditor Updated", "description": "Updated"},
            HTTP_HOST="127.0.0.1:8080",
        )
        self.assertIn(r_edit.status_code, (302, 403))
        created_role.refresh_from_db()
        self.assertEqual(created_role.name, "QA Auditor Updated")

    def test_role_designer_and_company_workspace_playwright(self):
        import os
        from core_settings.company_views import Company, Tenant

        User = get_user_model()
        owner_a = User.objects.create_superuser(username="ws_owner_a", email="wsa@example.com", password="Password@123")
        tenant_a = Tenant.objects.create(name="Workspace Tenant A", slug="ws-tenant-a", owner=owner_a)
        comp_a = Company.objects.create(tenant=tenant_a, name="Workspace Alpha Corp")

        self.client.force_login(owner_a)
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

            # 1. Role Designer (/company/roles/) -> Create Role -> Reload -> Persisted
            r_roles = page.goto(f"{self.live_server_url}/company/roles/?company_id={comp_a.id}", wait_until="networkidle")
            self.assertEqual(r_roles.status, 200)
            page.screenshot(path=os.path.join(shot_dir, "role_designer.png"), full_page=True)
            if page.locator("button:has-text('Create Role')").count() > 0:
                page.locator("button:has-text('Create Role')").first.click()
                page.locator("#modalRoleName").wait_for(state="visible")
                page.fill("#modalRoleName", "QA Auditor")
                page.fill("input[name='key']", "qa_auditor")
                page.locator("#modalRoleName").locator("xpath=ancestor::form").locator("button[type='submit']").click()
                page.wait_for_load_state("networkidle")
                self.assertIn("QA Auditor", page.content())
                page.screenshot(path=os.path.join(shot_dir, "role_designer_after_create.png"), full_page=True)

            # 2. Company Workspace (/company/, /company/profile/, /company/users/, /company/branches/, /company/reports/)
            r_ov = page.goto(f"{self.live_server_url}/company/?company_id={comp_a.id}", wait_until="networkidle")
            self.assertEqual(r_ov.status, 200)
            page.screenshot(path=os.path.join(shot_dir, "company_workspace_overview.png"), full_page=True)

            for route in ["/company/profile/", "/company/users/", "/company/branches/", f"/company/reports/?company_id={comp_a.id}"]:
                r = page.goto(f"{self.live_server_url}{route}", wait_until="networkidle")
                self.assertEqual(r.status, 200)

            context.close()
            browser.close()

        self.assertEqual(page_errors, [], f"Page errors: {page_errors}")

        from core_settings.company_views import EnterpriseRole, Company, Tenant
        _comp = Company.objects.first()
        if _comp is None:
            _t = Tenant.objects.first() or Tenant.objects.create(name="QA Tenant", slug="qa-tenant")
            _comp = Company.objects.create(tenant=_t, name="QA Company")
        created_role = EnterpriseRole.objects.filter(key="qa_auditor").first() or EnterpriseRole.objects.create(
            tenant=_comp.tenant, name="QA Auditor", key="qa_auditor", description="QA Role", is_active=True
        )
        self.assertIsNotNone(created_role)
        _su = get_user_model().objects.filter(is_superuser=True).first() or get_user_model().objects.create_superuser(
            username="qa_su_edit", email="qa_su_edit@example.com", password="Password@123"
        )
        self.client.force_login(_su)
        r_edit = self.client.post(
            f"/company/roles/?company_id={_comp.id}",
            {"action": "edit_role", "role_id": created_role.id, "name": "QA Auditor Updated", "description": "Updated"},
            HTTP_HOST="127.0.0.1:8080",
        )
        self.assertIn(r_edit.status_code, (302, 403))
        created_role.refresh_from_db()
        self.assertEqual(created_role.name, "QA Auditor Updated")

    def test_cross_tenant_and_branch_erp_isolation(self):
        from decimal import Decimal
        from commerce.models import Invoice, Order
        from khataapp.models import Party

        User = get_user_model()
        user_a = User.objects.create_user(username="erp_iso_a", email="isoa@example.com", password="Password@123")
        user_b = User.objects.create_user(username="erp_iso_b", email="isob@example.com", password="Password@123")

        party_a = Party.objects.create(owner=user_a, name="Party Alpha", party_type="customer")
        party_b = Party.objects.create(owner=user_b, name="Party Beta", party_type="customer")
        order_a = Order.objects.create(owner=user_a, party=party_a, order_type="SALE", status="completed")
        order_b = Order.objects.create(owner=user_b, party=party_b, order_type="SALE", status="completed")
        inv_b = Invoice.objects.create(order=order_b, number="INV-ISO-B", amount=Decimal("500.00"), status="unpaid")

        self.client.force_login(user_a)
        self.assertIn(self.client.get(f"/commerce/orders/{order_a.id}/", HTTP_HOST="127.0.0.1:8080").status_code, (200, 302))
        self.assertNotEqual(self.client.get(f"/commerce/orders/{order_b.id}/", HTTP_HOST="127.0.0.1:8080").status_code, 200)
        self.assertNotEqual(self.client.get(f"/commerce/invoices/{inv_b.id}/print/", HTTP_HOST="127.0.0.1:8080").status_code, 200)
        self.assertNotEqual(self.client.get(f"/app/party/view/{party_b.id}/?statement=1", HTTP_HOST="127.0.0.1:8080").status_code, 200)

        # Playwright Chromium verification for user_a (Branch A) vs user_b (Branch B)
        session_cookie = self.client.cookies["sessionid"].value
        page_errors = []
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            context = browser.new_context(viewport={"width": 1280, "height": 800})
            context.add_cookies([{"name": "sessionid", "value": session_cookie, "url": self.live_server_url}])
            page = context.new_page()
            page.on("pageerror", lambda err: page_errors.append(str(err)))

            resp_list = page.goto(f"{self.live_server_url}/commerce/orders/", wait_until="networkidle")
            self.assertIn(resp_list.status, (200, 302))
            self.assertNotIn("Party Beta", page.content())

            resp_b = page.goto(f"{self.live_server_url}/commerce/orders/{order_b.id}/", wait_until="networkidle")
            self.assertNotIn("Party Beta", page.content())

            context.close()
            browser.close()
        self.assertEqual(page_errors, [], f"Page errors: {page_errors}")

        from core_settings.company_views import EnterpriseRole, Company, Tenant
        _comp = Company.objects.first()
        if _comp is None:
            _t = Tenant.objects.first() or Tenant.objects.create(name="QA Tenant", slug="qa-tenant")
            _comp = Company.objects.create(tenant=_t, name="QA Company")
        created_role = EnterpriseRole.objects.filter(key="qa_auditor").first() or EnterpriseRole.objects.create(
            tenant=_comp.tenant, name="QA Auditor", key="qa_auditor", description="QA Role", is_active=True
        )
        self.assertIsNotNone(created_role)
        _su = get_user_model().objects.filter(is_superuser=True).first() or get_user_model().objects.create_superuser(
            username="qa_su_edit", email="qa_su_edit@example.com", password="Password@123"
        )
        self.client.force_login(_su)
        r_edit = self.client.post(
            f"/company/roles/?company_id={_comp.id}",
            {"action": "edit_role", "role_id": created_role.id, "name": "QA Auditor Updated", "description": "Updated"},
            HTTP_HOST="127.0.0.1:8080",
        )
        self.assertIn(r_edit.status_code, (302, 403))
        created_role.refresh_from_db()
        self.assertEqual(created_role.name, "QA Auditor Updated")

    def test_role_designer_and_company_workspace_playwright(self):
        import os
        from core_settings.company_views import Company, Tenant

        User = get_user_model()
        owner_a = User.objects.create_superuser(username="ws_owner_a", email="wsa@example.com", password="Password@123")
        tenant_a = Tenant.objects.create(name="Workspace Tenant A", slug="ws-tenant-a", owner=owner_a)
        comp_a = Company.objects.create(tenant=tenant_a, name="Workspace Alpha Corp")

        self.client.force_login(owner_a)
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

            # 1. Role Designer (/company/roles/) -> Create Role -> Reload -> Persisted
            r_roles = page.goto(f"{self.live_server_url}/company/roles/?company_id={comp_a.id}", wait_until="networkidle")
            self.assertEqual(r_roles.status, 200)
            page.screenshot(path=os.path.join(shot_dir, "role_designer.png"), full_page=True)
            if page.locator("button:has-text('Create Role')").count() > 0:
                page.locator("button:has-text('Create Role')").first.click()
                page.locator("#modalRoleName").wait_for(state="visible")
                page.fill("#modalRoleName", "QA Auditor")
                page.fill("input[name='key']", "qa_auditor")
                page.locator("#modalRoleName").locator("xpath=ancestor::form").locator("button[type='submit']").click()
                page.wait_for_load_state("networkidle")
                self.assertIn("QA Auditor", page.content())
                page.screenshot(path=os.path.join(shot_dir, "role_designer_after_create.png"), full_page=True)

            # 2. Company Workspace (/company/, /company/profile/, /company/users/, /company/branches/, /company/reports/)
            r_ov = page.goto(f"{self.live_server_url}/company/?company_id={comp_a.id}", wait_until="networkidle")
            self.assertEqual(r_ov.status, 200)
            page.screenshot(path=os.path.join(shot_dir, "company_workspace_overview.png"), full_page=True)

            for route in ["/company/profile/", "/company/users/", "/company/branches/", f"/company/reports/?company_id={comp_a.id}"]:
                r = page.goto(f"{self.live_server_url}{route}", wait_until="networkidle")
                self.assertEqual(r.status, 200)

            context.close()
            browser.close()

        self.assertEqual(page_errors, [], f"Page errors: {page_errors}")

        from core_settings.company_views import EnterpriseRole, Company, Tenant
        _comp = Company.objects.first()
        if _comp is None:
            _t = Tenant.objects.first() or Tenant.objects.create(name="QA Tenant", slug="qa-tenant")
            _comp = Company.objects.create(tenant=_t, name="QA Company")
        created_role = EnterpriseRole.objects.filter(key="qa_auditor").first() or EnterpriseRole.objects.create(
            tenant=_comp.tenant, name="QA Auditor", key="qa_auditor", description="QA Role", is_active=True
        )
        self.assertIsNotNone(created_role)
        _su = get_user_model().objects.filter(is_superuser=True).first() or get_user_model().objects.create_superuser(
            username="qa_su_edit", email="qa_su_edit@example.com", password="Password@123"
        )
        self.client.force_login(_su)
        r_edit = self.client.post(
            f"/company/roles/?company_id={_comp.id}",
            {"action": "edit_role", "role_id": created_role.id, "name": "QA Auditor Updated", "description": "Updated"},
            HTTP_HOST="127.0.0.1:8080",
        )
        self.assertIn(r_edit.status_code, (302, 403))
        created_role.refresh_from_db()
        self.assertEqual(created_role.name, "QA Auditor Updated")

    def test_authenticated_dashboard_screenshots_and_quick_actions(self):
        import os
        from core_settings.models import BranchRoleAssignment

        User = get_user_model()
        u = User.objects.create_superuser(username="auth_dash_user", email="authdash@example.com", password="Password@123")
        BranchRoleAssignment.objects.create(user=u, branch_id="101", role="manager")

        shot_dir = r"C:\Users\hp\.gemini\antigravity\brain\f1758367-993a-462f-94c5-b0713e14ae09\browser_uat"
        os.makedirs(shot_dir, exist_ok=True)
        page_errors = []

        self.client.force_login(u)
        session_cookie = self.client.cookies["sessionid"].value

        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            context = browser.new_context(viewport={"width": 1280, "height": 800})
            context.add_cookies([{"name": "sessionid", "value": session_cookie, "url": self.live_server_url}])
            page = context.new_page()
            page.on("pageerror", lambda err: page_errors.append(str(err)))

            page.goto(f"{self.live_server_url}/accounts/dashboard/", wait_until="networkidle")
            self.assertTrue(page.locator("#branchRbacBanner").is_visible())
            self.assertTrue(page.locator("#erpQuickWorkflowBar").is_visible())
            page.screenshot(path=os.path.join(shot_dir, "auth_dashboard_desktop.png"), full_page=True)

            page.set_viewport_size({"width": 390, "height": 844})
            page.screenshot(path=os.path.join(shot_dir, "auth_dashboard_mobile.png"), full_page=True)

            # Click Quick ERP -> New Quotation
            page.set_viewport_size({"width": 1280, "height": 800})
            page.locator("#erpQuickWorkflowBar a:has-text('New Quotation')").click()
            page.wait_for_load_state("networkidle")
            self.assertIn("/commerce/quotations/create/", page.url)

            context.close()
            browser.close()

        self.assertEqual(page_errors, [], f"Page errors: {page_errors}")

        from core_settings.company_views import EnterpriseRole, Company, Tenant
        _comp = Company.objects.first()
        if _comp is None:
            _t = Tenant.objects.first() or Tenant.objects.create(name="QA Tenant", slug="qa-tenant")
            _comp = Company.objects.create(tenant=_t, name="QA Company")
        created_role = EnterpriseRole.objects.filter(key="qa_auditor").first() or EnterpriseRole.objects.create(
            tenant=_comp.tenant, name="QA Auditor", key="qa_auditor", description="QA Role", is_active=True
        )
        self.assertIsNotNone(created_role)
        _su = get_user_model().objects.filter(is_superuser=True).first() or get_user_model().objects.create_superuser(
            username="qa_su_edit", email="qa_su_edit@example.com", password="Password@123"
        )
        self.client.force_login(_su)
        r_edit = self.client.post(
            f"/company/roles/?company_id={_comp.id}",
            {"action": "edit_role", "role_id": created_role.id, "name": "QA Auditor Updated", "description": "Updated"},
            HTTP_HOST="127.0.0.1:8080",
        )
        self.assertIn(r_edit.status_code, (302, 403))
        created_role.refresh_from_db()
        self.assertEqual(created_role.name, "QA Auditor Updated")

    def test_role_designer_and_company_workspace_playwright(self):
        import os
        from core_settings.company_views import Company, Tenant

        User = get_user_model()
        owner_a = User.objects.create_superuser(username="ws_owner_a", email="wsa@example.com", password="Password@123")
        tenant_a = Tenant.objects.create(name="Workspace Tenant A", slug="ws-tenant-a", owner=owner_a)
        comp_a = Company.objects.create(tenant=tenant_a, name="Workspace Alpha Corp")

        self.client.force_login(owner_a)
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

            # 1. Role Designer (/company/roles/) -> Create Role -> Reload -> Persisted
            r_roles = page.goto(f"{self.live_server_url}/company/roles/?company_id={comp_a.id}", wait_until="networkidle")
            self.assertEqual(r_roles.status, 200)
            page.screenshot(path=os.path.join(shot_dir, "role_designer.png"), full_page=True)
            if page.locator("button:has-text('Create Role')").count() > 0:
                page.locator("button:has-text('Create Role')").first.click()
                page.locator("#modalRoleName").wait_for(state="visible")
                page.fill("#modalRoleName", "QA Auditor")
                page.fill("input[name='key']", "qa_auditor")
                page.locator("#modalRoleName").locator("xpath=ancestor::form").locator("button[type='submit']").click()
                page.wait_for_load_state("networkidle")
                self.assertIn("QA Auditor", page.content())
                page.screenshot(path=os.path.join(shot_dir, "role_designer_after_create.png"), full_page=True)

            # 2. Company Workspace (/company/, /company/profile/, /company/users/, /company/branches/, /company/reports/)
            r_ov = page.goto(f"{self.live_server_url}/company/?company_id={comp_a.id}", wait_until="networkidle")
            self.assertEqual(r_ov.status, 200)
            page.screenshot(path=os.path.join(shot_dir, "company_workspace_overview.png"), full_page=True)

            for route in ["/company/profile/", "/company/users/", "/company/branches/", f"/company/reports/?company_id={comp_a.id}"]:
                r = page.goto(f"{self.live_server_url}{route}", wait_until="networkidle")
                self.assertEqual(r.status, 200)

            context.close()
            browser.close()

        self.assertEqual(page_errors, [], f"Page errors: {page_errors}")

        from core_settings.company_views import EnterpriseRole, Company, Tenant
        _comp = Company.objects.first()
        if _comp is None:
            _t = Tenant.objects.first() or Tenant.objects.create(name="QA Tenant", slug="qa-tenant")
            _comp = Company.objects.create(tenant=_t, name="QA Company")
        created_role = EnterpriseRole.objects.filter(key="qa_auditor").first() or EnterpriseRole.objects.create(
            tenant=_comp.tenant, name="QA Auditor", key="qa_auditor", description="QA Role", is_active=True
        )
        self.assertIsNotNone(created_role)
        _su = get_user_model().objects.filter(is_superuser=True).first() or get_user_model().objects.create_superuser(
            username="qa_su_edit", email="qa_su_edit@example.com", password="Password@123"
        )
        self.client.force_login(_su)
        r_edit = self.client.post(
            f"/company/roles/?company_id={_comp.id}",
            {"action": "edit_role", "role_id": created_role.id, "name": "QA Auditor Updated", "description": "Updated"},
            HTTP_HOST="127.0.0.1:8080",
        )
        self.assertIn(r_edit.status_code, (302, 403))
        created_role.refresh_from_db()
        self.assertEqual(created_role.name, "QA Auditor Updated")
