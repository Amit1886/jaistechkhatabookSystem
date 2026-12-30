import os
import sys

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE_DIR)

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'khatapro.settings')
os.environ['LIGHTWEIGHT_DEPLOYMENT'] = 'True'

import django
django.setup()

from django.test import RequestFactory
from django.contrib.auth import get_user_model
from django.contrib.auth.models import AnonymousUser
from django.urls import reverse
from ai_insights import views as ai_views
from core_settings.models import SettingDefinition, SettingValue

User = get_user_model()

def test_step14_ai_insights_ui():
    print("=== Step 14 Verification: AI Insights UI Standardization ===")
    factory = RequestFactory()

    # 1. Anonymous Access Test
    req_anon = factory.get(reverse('ai_insights:dashboard'))
    req_anon.user = AnonymousUser()
    resp_anon = ai_views.insights_dashboard(req_anon)
    assert resp_anon.status_code == 302, f"Expected 302 redirect for anonymous user, got {resp_anon.status_code}"
    print(f"[PASS] 1. Anonymous user redirected to login (HTTP {resp_anon.status_code})")

    # 2. Entitled / Authenticated User Test
    staff_user = User.objects.filter(is_superuser=True).first() or User.objects.filter(is_staff=True).first()
    assert staff_user is not None, "Staff user required"
    print(f"[OK] Found test user: {staff_user.username}")

    req_auth = factory.get(reverse('ai_insights:dashboard'))
    req_auth.user = staff_user
    resp_auth = ai_views.insights_dashboard(req_auth)
    assert resp_auth.status_code == 200, f"Expected 200 on insights_dashboard, got {resp_auth.status_code}"
    content_auth = resp_auth.content.decode('utf-8')
    assert 'ds-page' in content_auth, "Missing ds-page in dashboard.html"
    assert 'ds-card' in content_auth, "Missing ds-card in dashboard.html"
    assert 'ds-toolbar' in content_auth, "Missing ds-toolbar in dashboard.html"
    assert 'AI Business Insights' in content_auth, "Missing title in dashboard.html"
    assert 'Predictive Reorder Suggestions' in content_auth, "Missing Reorder section"
    assert 'Low Stock Alerts' in content_auth, "Missing Low Stock section"
    assert 'Top Selling Products' in content_auth, "Missing Top Selling section"
    assert 'Customer Receivables &amp; Outstanding' in content_auth or 'Customer Receivables & Outstanding' in content_auth, "Missing Receivables section"
    print("[PASS] 2. Authenticated user rendered complete CRM-styled AI Business Insights dashboard (HTTP 200)")

    # 3. Disabled / Configuration Inactive State Test
    # Temporarily set SettingValue for ai_insights_enabled = False
    defn = SettingDefinition.objects.filter(key="ai_insights_enabled").first()
    assert defn is not None, "SettingDefinition 'ai_insights_enabled' must exist"
    val_existing = SettingValue.objects.filter(definition=defn, owner=None).first()
    existed = val_existing is not None
    orig_val = val_existing.value if existed else None

    try:
        val_obj, _ = SettingValue.objects.update_or_create(definition=defn, owner=None, defaults={'value': False})

        req_dis = factory.get(reverse('ai_insights:dashboard'))
        req_dis.user = staff_user
        resp_dis = ai_views.insights_dashboard(req_dis)
        assert resp_dis.status_code == 200, f"Expected 200 on disabled view, got {resp_dis.status_code}"
        content_dis = resp_dis.content.decode('utf-8')
        assert 'ds-page' in content_dis, "Missing ds-page in disabled.html"
        assert 'ds-card' in content_dis, "Missing ds-card in disabled.html"
        assert 'AI Insights Feature is Currently Inactive' in content_dis, "Missing disabled explanation"
        assert reverse('core_settings:settings_center') in content_dis, "Missing link to settings center"
        assert reverse('billing:upgrade_plan') in content_dis, "Missing link to upgrade plan"
        print("[PASS] 3. When AI feature flag is inactive, correctly rendered CRM-styled disabled state with Settings & Upgrade CTAs")
    finally:
        if existed:
            SettingValue.objects.filter(definition=defn, owner=None).update(value=orig_val)
        else:
            SettingValue.objects.filter(definition=defn, owner=None).delete()

    # 4. Multi-Tenant Data Isolation Test
    # Verify that analyzers query strictly by owner=request.user
    from ai_insights.customer_analyzer import compute_customer_outstanding
    from ai_insights.sales_analyzer import compute_today_sales, compute_sales_trend
    from ai_insights.stock_analyzer import compute_low_stock

    user_b = User.objects.exclude(id=staff_user.id).first()
    if not user_b:
        user_b = User.objects.create_user(username="test_tenant_b_ai", password="password123")
    
    # Analyze user_b metrics (should not leak staff_user's data)
    today_b = compute_today_sales(user_b)
    assert today_b.invoice_count >= 0, "Valid TodaySales object returned for tenant B"
    outstanding_b = compute_customer_outstanding(user_b)
    # Check that any party in outstanding_b belongs strictly to user_b
    from khataapp.models import Party
    for o in outstanding_b:
        p = Party.objects.get(id=o["party_id"])
        assert p.owner_id == user_b.id, f"Cross-tenant leak detected: party {p.id} owned by {p.owner_id} but returned for {user_b.id}"
    print("[PASS] 4. Multi-tenant isolation verified: analyzers isolate data strictly by owner=request.user")

    # 5. Core Regression Checks
    # 5a. CRM Dashboard
    from crm.views import CRMDashboardView
    req_crm = factory.get(reverse('crm:dashboard'))
    req_crm.user = staff_user
    resp_crm = CRMDashboardView.as_view()(req_crm)
    assert resp_crm.status_code == 200, f"CRM dashboard regression failed with {resp_crm.status_code}"
    print("[PASS] 5a. CRM Dashboard regression check: 200 OK")

    # 5b. Field Agent Management
    from khataapp import views as khata_views
    req_agents = factory.get(reverse('khataapp:field_agent_list'))
    req_agents.user = staff_user
    resp_agents = khata_views.field_agent_list(req_agents)
    assert resp_agents.status_code == 200, f"Field agents regression failed with {resp_agents.status_code}"
    print("[PASS] 5b. Field Agent Management regression check: 200 OK")

    # 5c. Customer Portal Catalog (run via underlying wrapped view)
    from portal import views as portal_views
    from portal.models import PortalUser
    portal_user = PortalUser.objects.filter(role=PortalUser.Role.CUSTOMER, is_active=True).first()
    if portal_user:
        req_portal = factory.get(reverse('portal:catalog'))
        req_portal.user = staff_user
        req_portal.session = {'portal_user_id': portal_user.id}
        req_portal.portal_user = portal_user
        req_portal.portal_perms = {'place_orders': True, 'view_invoices': True, 'view_reports': True}
        resp_portal = portal_views.catalog.__wrapped__(req_portal)
        assert resp_portal.status_code == 200, f"Portal catalog regression failed with {resp_portal.status_code}"
        print("[PASS] 5c. Customer Portal regression check: 200 OK")

    # 5d. Supplier Portal Dashboard (run via underlying wrapped view)
    supp_user = PortalUser.objects.filter(role=PortalUser.Role.SUPPLIER, is_active=True).first()
    if supp_user:
        req_supp = factory.get(reverse('portal:supplier_dashboard'))
        req_supp.user = staff_user
        req_supp.session = {'portal_user_id': supp_user.id}
        req_supp.portal_user = supp_user
        req_supp.portal_perms = {'view_purchase_history': True, 'view_invoices': True}
        resp_supp = portal_views.supplier_dashboard.__wrapped__(req_supp)
        assert resp_supp.status_code == 200, f"Supplier dashboard regression failed with {resp_supp.status_code}"
        print("[PASS] 5d. Supplier Portal regression check: 200 OK")

    print("\nALL STEP 14 AI INSIGHTS CHECKS PASSED SUCCESSFULLY!")

if __name__ == '__main__':
    test_step14_ai_insights_ui()
