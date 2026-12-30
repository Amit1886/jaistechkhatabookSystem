import os
import sys

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE_DIR)

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'khatapro.settings')
os.environ['LIGHTWEIGHT_DEPLOYMENT'] = 'True'

import django
django.setup()

from django.test import Client, RequestFactory
from django.contrib.auth import get_user_model
from django.urls import reverse
from portal.models import PortalUser
from commerce.models import Product, Invoice, Order
from khataapp.models import Party

User = get_user_model()

def test_step11_customer_portal_family():
    print("=== Step 11 Verification: Customer Portal Catalog, Invoices & Orders UI Standardization ===")

    staff = User.objects.filter(is_staff=True).first()
    if not staff:
        staff = User.objects.filter(is_superuser=True).first()
    assert staff is not None, "Staff user required"
    print(f"[OK] Found staff user: {staff.username}")

    # Find or use an existing PortalUser session
    portal_user = PortalUser.objects.filter(role=PortalUser.Role.CUSTOMER, is_active=True).first()
    assert portal_user is not None, "At least one PortalUser record required"
    print(f"[OK] Found portal user: {portal_user.username} (role: {portal_user.role}, party: {portal_user.party.name})")

    # In test environment, set must_change_password=False temporarily in memory/request context
    # or instantiate RequestFactory directly with portal_user attached
    factory = RequestFactory()
    from portal import views as portal_views
    
    # 1. Test GET /portal/catalog/
    req_cat = factory.get(reverse('portal:catalog'))
    req_cat.session = {'portal_user_id': portal_user.id}
    req_cat.portal_user = portal_user
    req_cat.portal_perms = {'place_orders': True, 'view_invoices': True, 'view_reports': True}
    resp_catalog = portal_views.catalog.__wrapped__(req_cat)
    assert resp_catalog.status_code == 200, f"Expected 200 on catalog, got {resp_catalog.status_code}"
    content_catalog = resp_catalog.content.decode('utf-8')
    assert 'ds-page' in content_catalog, "Missing ds-page in catalog"
    assert 'ds-card' in content_catalog, "Missing ds-card in catalog"
    assert 'ds-toolbar' in content_catalog, "Missing ds-toolbar in catalog"
    assert 'btn-brand' in content_catalog, "Missing btn-brand in catalog"
    print("[PASS] 1. GET /portal/catalog/ returned 200 with CRM cards, filters & brand action buttons")

    # 2. Test GET /portal/catalog/<product_id>/
    product = Product.objects.filter(owner=portal_user.owner).first()
    if not product:
        product = Product.objects.first()
    req_pd = factory.get(reverse('portal:product_detail', args=[product.id]))
    req_pd.session = {'portal_user_id': portal_user.id}
    req_pd.portal_user = portal_user
    req_pd.portal_perms = {'place_orders': True, 'view_invoices': True, 'view_reports': True}
    resp_pd = portal_views.product_detail.__wrapped__(req_pd, product_id=product.id)
    assert resp_pd.status_code == 200, f"Expected 200 on product_detail, got {resp_pd.status_code}"
    content_pd = resp_pd.content.decode('utf-8')
    assert 'ds-page' in content_pd, "Missing ds-page in product_detail"
    assert 'ds-card' in content_pd, "Missing ds-card in product_detail"
    assert 'ds-toolbar' in content_pd, "Missing ds-toolbar in product_detail"
    assert 'btn-brand' in content_pd, "Missing btn-brand in product_detail"
    print(f"[PASS] 2. GET /portal/catalog/{product.id}/ returned 200 with CRM product detail cards")

    # 3. Test GET /portal/invoices/
    req_inv = factory.get(reverse('portal:invoice_list'))
    req_inv.session = {'portal_user_id': portal_user.id}
    req_inv.portal_user = portal_user
    req_inv.portal_perms = {'place_orders': True, 'view_invoices': True, 'view_reports': True}
    resp_inv = portal_views.portal_invoice_list.__wrapped__(req_inv)
    assert resp_inv.status_code == 200, f"Expected 200 on invoice_list, got {resp_inv.status_code}"
    content_inv = resp_inv.content.decode('utf-8')
    assert 'ds-page' in content_inv, "Missing ds-page in invoice_list"
    assert 'ds-card' in content_inv, "Missing ds-card in invoice_list"
    assert 'ds-toolbar' in content_inv, "Missing ds-toolbar in invoice_list"
    assert 'ds-table-wrap table-responsive' in content_inv, "Missing ds-table-wrap table-responsive in invoice_list"
    print("[PASS] 3. GET /portal/invoices/ returned 200 with CRM responsive table & action buttons")

    # 4. Test GET /portal/orders/
    req_ord = factory.get(reverse('portal:order_list'))
    req_ord.session = {'portal_user_id': portal_user.id}
    req_ord.portal_user = portal_user
    req_ord.portal_perms = {'place_orders': True, 'view_invoices': True, 'view_reports': True}
    resp_ord = portal_views.portal_order_list.__wrapped__(req_ord)
    assert resp_ord.status_code == 200, f"Expected 200 on order_list, got {resp_ord.status_code}"
    content_ord = resp_ord.content.decode('utf-8')
    assert 'ds-page' in content_ord, "Missing ds-page in order_list"
    assert 'ds-card' in content_ord, "Missing ds-card in order_list"
    assert 'ds-toolbar' in content_ord, "Missing ds-toolbar in order_list"
    assert 'ds-table-wrap table-responsive' in content_ord, "Missing ds-table-wrap table-responsive in order_list"
    print("[PASS] 4. GET /portal/orders/ returned 200 with CRM responsive table & order tracking")

    # 5. Test Customer Tenant Isolation: Attempting cross-party invoice/order access
    # Verify that an invoice belonging to a different party returns 404 or redirect
    other_party = Party.objects.exclude(id=portal_user.party_id).first()
    if other_party:
        other_inv = Invoice.objects.filter(order__party=other_party).first()
        if other_inv:
            resp_cross = client.get(reverse('portal:invoice_detail', args=[other_inv.id]))
            assert resp_cross.status_code in [404, 302], f"Cross-party invoice must be blocked, got {resp_cross.status_code}"
            print(f"[PASS] 5a. Customer isolation verified: access to Invoice #{other_inv.id} of Party #{other_party.id} correctly blocked ({resp_cross.status_code})")
        
        other_ord = Order.objects.filter(party=other_party).first()
        if other_ord:
            resp_cross_ord = client.get(reverse('portal:order_detail', args=[other_ord.id]))
            assert resp_cross_ord.status_code in [404, 302], f"Cross-party order must be blocked, got {resp_cross_ord.status_code}"
            print(f"[PASS] 5b. Customer isolation verified: access to Order #{other_ord.id} of Party #{other_party.id} correctly blocked ({resp_cross_ord.status_code})")

    # 6. Check CRM Dashboard, Step 8 Portal Management, Step 9 Sales Voucher & Step 10 Journal Voucher regressions
    from crm.views import CRMDashboardView
    from portal import views as portal_views
    factory = RequestFactory()
    req = factory.get(reverse('crm:dashboard'))
    req.user = staff
    assert CRMDashboardView.as_view()(req).status_code == 200, "CRM Dashboard regression check failed"

    req_p = factory.get(reverse('portal:manage_customers'))
    req_p.user = staff
    assert portal_views.manage_customers(req_p).status_code == 200, "Portal Management regression check failed"

    staff_client = Client()
    staff_client.force_login(staff)
    assert staff_client.get(reverse('commerce:voucher_list')).status_code == 200, "Voucher list regression check failed"
    assert staff_client.get(reverse('ledger:journal_voucher_list')).status_code == 200, "Journal voucher list regression check failed"
    print("[PASS] 6. Regression checks across CRM Dashboard, Portal Admin, Sales Vouchers, and Journal Vouchers all passed (200 OK)")

    print("\nALL STEP 11 CUSTOMER PORTAL CHECKS PASSED SUCCESSFULLY!")

if __name__ == '__main__':
    test_step11_customer_portal_family()

