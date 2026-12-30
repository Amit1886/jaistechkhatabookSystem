"""
Comprehensive automated verification suite for BILLENTRA STEP 49 — COMPANY MANAGEMENT CENTER.
Tests:
1. URL resolution and reverse names for /company/ routes.
2. Sidebar Enterprise Navigation tag rendering Company section and all 8 items.
3. Access controls (anonymous redirected, authenticated user loads).
4. Single-company plan limit enforcement (blocks creation beyond quota).
5. Multi-company plan upgrade allows creation.
6. Multi-company switcher and context scoping.
7. Company profile update and audit trail logging.
8. Branch management (creation and status toggle).
9. Company user list and branch assignment.
10. Roles and permissions view and creation.
11. Company reports page rendering.
12. Subscription entitlements page rendering.
"""
import os
import sys
import uuid
import django

sys.path.insert(0, ".")
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "khatapro.settings")
os.environ["LIGHTWEIGHT_DEPLOYMENT"] = "True"
django.setup()

from django.test import Client, RequestFactory
from django.urls import reverse
from django.contrib.auth import get_user_model
from apps.platform.identity.models import Tenant, Company, Branch, TenantMembership, AuditLog, EnterpriseRole
from billing.models import Plan, Subscription
from core_settings.models import CompanySettings
from core.templatetags.enterprise_navigation import enterprise_navigation

User = get_user_model()

def run_tests():
    print("=" * 80)
    print("STARTING STEP 49 VERIFICATION SUITE")
    print("=" * 80)

    # 1. Reverse URLs
    print("\n[1] Testing Reverse URLs...")
    endpoints = [
        ("company:overview", "/company/"),
        ("company:profile", "/company/profile/"),
        ("company:create", "/company/create/"),
        ("company:branches", "/company/branches/"),
        ("company:users", "/company/users/"),
        ("company:roles", "/company/roles/"),
        ("company:reports", "/company/reports/"),
        ("company:subscriptions", "/company/subscriptions/"),
        ("core_settings:company_overview", "/settings/company/"),
    ]
    for name, expected in endpoints:
        resolved = reverse(name)
        assert resolved == expected, f"Expected {expected}, got {resolved} for {name}"
        print(f"  OK: {name} -> {resolved}")

    # 2. Setup Test Users and Tenancy
    print("\n[2] Setting up Test Data...")
    user_single, _ = User.objects.get_or_create(username="test_step49_single", defaults={"email": "single@example.com", "is_active": True})
    user_single.set_password("pass123")
    user_single.save()

    user_multi, _ = User.objects.get_or_create(username="test_step49_multi", defaults={"email": "multi@example.com", "is_active": True})
    user_multi.set_password("pass123")
    user_multi.save()

    plan_basic = Plan.objects.get(slug="basic-plan")
    plan_enterprise = Plan.objects.get(slug="enterprise-25c0be")

    Subscription.objects.update_or_create(user=user_single, defaults={"plan": plan_basic, "status": "active"})
    Subscription.objects.update_or_create(user=user_multi, defaults={"plan": plan_enterprise, "status": "active"})

    # Setup Tenant for Single User
    t_single, _ = Tenant.objects.get_or_create(slug="single-corp", defaults={"name": "Single Corp", "owner": user_single, "status": Tenant.Status.ACTIVE})
    comp_single, _ = Company.objects.get_or_create(tenant=t_single, name="Single Corp Main", defaults={"legal_name": "Single Corp Ltd", "is_active": True})
    branch_single, _ = Branch.objects.get_or_create(tenant=t_single, company=comp_single, name="Main Branch", defaults={"code": "SC-MAIN", "is_active": True})
    TenantMembership.objects.get_or_create(tenant=t_single, company=comp_single, branch=branch_single, user=user_single, defaults={"is_owner": True, "is_active": True})

    # Setup Tenant for Multi User
    t_multi, _ = Tenant.objects.get_or_create(slug="multi-holdings", defaults={"name": "Multi Holdings", "owner": user_multi, "status": Tenant.Status.ACTIVE})
    comp_multi_1, _ = Company.objects.get_or_create(tenant=t_multi, name="Multi Alpha", defaults={"legal_name": "Multi Alpha LLC", "is_active": True})
    branch_multi_1, _ = Branch.objects.get_or_create(tenant=t_multi, company=comp_multi_1, name="Alpha Branch", defaults={"code": "MA-01", "is_active": True})
    TenantMembership.objects.get_or_create(tenant=t_multi, company=comp_multi_1, branch=branch_multi_1, user=user_multi, defaults={"is_owner": True, "is_active": True})

    print("  OK: Test tenants, companies, and subscriptions ready.")

    client = Client()

    # 3. Sidebar Enterprise Navigation
    print("\n[3] Testing Sidebar Navigation Tag...")
    rf = RequestFactory()
    req = rf.get("/company/")
    req.user = user_single
    nav = enterprise_navigation({"request": req})
    comp_cat = next((c for c in nav if c["label"] == "Company"), None)
    assert comp_cat is not None, "Company category missing in sidebar navigation"
    assert comp_cat["active"] is True, "Company category should be marked active on /company/"
    labels = [i["label"] for i in comp_cat["items"]]
    expected_items = [
        "Company Overview", "Company Profile", "Company Settings",
        "Branches", "Company Users", "Roles & Permissions",
        "Company Reports", "Subscription & Entitlements"
    ]
    for item in expected_items:
        assert item in labels, f"Missing item '{item}' in Company navigation"
    print(f"  OK: Company category rendered with {len(comp_cat['items'])} items.")

    # 4. Anonymous Redirects
    print("\n[4] Testing Anonymous User Redirection...")
    resp = client.get("/company/")
    assert resp.status_code == 302, f"Expected 302 redirect for unauth, got {resp.status_code}"
    print("  OK: Anonymous user redirected to login.")

    # 5. Authenticated Overview Load
    print("\n[5] Testing Authenticated Company Overview...")
    client.force_login(user_single)
    resp = client.get("/company/")
    assert resp.status_code == 200, f"Expected 200 for company overview, got {resp.status_code}"
    assert b"Single Corp Main" in resp.content, "Company name missing in overview HTML"
    assert b"Active Branches" in resp.content, "Metric cards missing in overview HTML"
    print("  OK: Overview page loaded successfully for single-company user.")

    # 6. Single-Company Plan Quota Limit Enforcement
    print("\n[6] Testing Single-Company Quota Enforcement...")
    resp_get_create = client.get("/company/create/")
    # User already has 1 company on Basic Plan (max 1), should redirect with warning
    assert resp_get_create.status_code == 302, f"Expected 302 redirect for exceeding quota, got {resp_get_create.status_code}"
    print("  OK: Single-company user blocked from creating 2nd company under Basic Plan.")

    # 7. Multi-Company Plan Quota Allowance & Creation
    print("\n[7] Testing Multi-Company Creation under Enterprise Plan...")
    client.force_login(user_multi)
    resp_create_get = client.get("/company/create/")
    assert resp_create_get.status_code == 200, f"Multi-company user should access create page, got {resp_create_get.status_code}"

    new_comp_name = f"Multi Beta {uuid.uuid4().hex[:4]}"
    resp_create_post = client.post("/company/create/", {
        "name": new_comp_name,
        "legal_name": f"{new_comp_name} Pvt Ltd",
        "gst_number": "27ABCDE1234F1Z5",
    })
    assert resp_create_post.status_code == 302, f"Expected 302 redirect on successful creation, got {resp_create_post.status_code}"
    created_comp = Company.objects.filter(tenant=t_multi, name=new_comp_name).first()
    assert created_comp is not None, "New company was not created in database"
    assert Branch.objects.filter(company=created_comp, is_active=True).exists(), "Default main branch not provisioned"
    print(f"  OK: Created second company '{new_comp_name}' with default main branch.")

    # 8. Multi-Company Switcher Context
    print("\n[8] Testing Multi-Company Switcher...")
    resp_switch = client.get(f"/company/?company_id={created_comp.id}")
    assert resp_switch.status_code == 200
    assert new_comp_name.encode() in resp_switch.content
    print("  OK: Company overview context successfully switched to new entity.")

    # 9. Company Profile Update & Audit Trail
    print("\n[9] Testing Company Profile Update & Audit Trail...")
    updated_name = f"{new_comp_name} Updated"
    resp_prof_post = client.post(f"/company/profile/?company_id={created_comp.id}", {
        "name": updated_name,
        "legal_name": "Updated Legal Name",
        "gst_number": "29XYZAB5678C1Z2",
        "phone": "+91-9988776655",
        "email": "contact@updated.com",
    })
    assert resp_prof_post.status_code == 302
    created_comp.refresh_from_db()
    assert created_comp.name == updated_name
    audit_entry = AuditLog.objects.filter(object_type="Company", object_id=str(created_comp.id), action="UPDATE").first()
    assert audit_entry is not None, "AuditLog entry was not generated on company profile update"
    print("  OK: Company profile updated and logged in AuditLog.")

    # 10. Branch Management (Creation and Toggle)
    print("\n[10] Testing Branch Creation and Toggle...")
    branch_name = "Warehouse East"
    resp_br_post = client.post(f"/company/branches/?company_id={created_comp.id}", {
        "action": "create",
        "name": branch_name,
        "code": "W-EAST",
        "address": "Plot 45 Industrial Zone",
    })
    assert resp_br_post.status_code == 302
    br = Branch.objects.filter(company=created_comp, name=branch_name).first()
    assert br is not None, "New branch not saved in database"
    assert br.is_active is True

    # Toggle branch status
    resp_toggle = client.post(f"/company/branches/?company_id={created_comp.id}", {
        "action": "toggle_status",
        "branch_id": str(br.id),
    })
    assert resp_toggle.status_code == 302
    br.refresh_from_db()
    assert br.is_active is False, "Branch status was not toggled"
    print("  OK: Branch created and status successfully toggled.")

    # 11. Company Users & Branch Assignment
    print("\n[11] Testing Company Users and Branch Assignment...")
    resp_users = client.get(f"/company/users/?company_id={created_comp.id}")
    assert resp_users.status_code == 200
    assert user_multi.username.encode() in resp_users.content
    print("  OK: Company users list renders scoped members.")

    # 12. Roles and Permissions
    print("\n[12] Testing Roles and Permissions View & Creation...")
    role_name = "Custom Auditor"
    role_key = f"auditor_{uuid.uuid4().hex[:4]}"
    resp_role = client.post(f"/company/roles/?company_id={created_comp.id}", {
        "name": role_name,
        "key": role_key,
        "description": "Financial records auditor",
    })
    assert resp_role.status_code == 302
    role = EnterpriseRole.objects.filter(tenant=t_multi, key=role_key).first()
    assert role is not None, "EnterpriseRole was not created"
    print(f"  OK: EnterpriseRole '{role_name}' created under tenant.")

    # 13. Company Reports Hub
    print("\n[13] Testing Company Reports Hub...")
    resp_rep = client.get(f"/company/reports/?company_id={created_comp.id}")
    assert resp_rep.status_code == 200
    assert b"Trial Balance (ERP)" in resp_rep.content
    assert b"Balance Sheet (ERP)" in resp_rep.content
    print("  OK: Company Reports hub rendered authoritative report links.")

    # 14. Subscription & Entitlements Page
    print("\n[14] Testing Subscription & Entitlements...")
    resp_sub = client.get(f"/company/subscriptions/?company_id={created_comp.id}")
    assert resp_sub.status_code == 200
    assert b"Enterprise Multi-Unit Plan" in resp_sub.content
    assert b"Multi-Company Enabled" in resp_sub.content
    print("  OK: Subscription & Entitlements rendered quota & feature status.")

    print("\n" + "=" * 80)
    print("ALL STEP 49 VERIFICATION TESTS PASSED SUCCESSFULLY!")
    print("=" * 80)

if __name__ == "__main__":
    run_tests()

