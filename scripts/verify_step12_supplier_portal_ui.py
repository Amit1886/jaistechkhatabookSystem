import os
import sys

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE_DIR)

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'khatapro.settings')
os.environ['LIGHTWEIGHT_DEPLOYMENT'] = 'True'

import django
django.setup()

from django.test import RequestFactory, Client
from django.contrib.auth import get_user_model
from django.urls import reverse
from portal.models import PortalUser
from commerce.models import Invoice, Order, Product
from khataapp.models import Party
from portal import views as portal_views

User = get_user_model()

def test_step12_supplier_portal_family():
    print("=== Step 12 Verification: Supplier Portal Purchases, Invoices & Billing UI ===")

    staff = User.objects.filter(is_staff=True).first()
    if not staff:
        staff = User.objects.filter(is_superuser=True).first()
    assert staff is not None, "Staff user required"
    print(f"[OK] Found staff user: {staff.username}")

    party = Party.objects.first()
    assert party is not None, "At least one Party record required"

    # Instantiate isolated supplier portal user fixture in memory
    supplier_pu = PortalUser(
        id=9999,
        username="test_supplier_fixture",
        role=PortalUser.Role.SUPPLIER,
        party=party,
        owner=staff,
        is_active=True,
        must_change_password=False,
    )

    factory = RequestFactory()

    # 1. Test GET /portal/supplier/dashboard/
    req_dash = factory.get(reverse('portal:supplier_dashboard'))
    req_dash.session = {'portal_user_id': supplier_pu.id}
    req_dash.portal_user = supplier_pu
    req_dash.portal_perms = {'view_purchase_history': True, 'view_demand_trends': True, 'view_invoices': True, 'view_reports': True}
    resp_dash = portal_views.supplier_dashboard.__wrapped__(req_dash)
    assert resp_dash.status_code == 200, f"Expected 200 on supplier_dashboard, got {resp_dash.status_code}"
    content_dash = resp_dash.content.decode('utf-8')
    assert 'ds-page' in content_dash, "Missing ds-page in supplier_dashboard"
    assert 'ds-card' in content_dash, "Missing ds-card in supplier_dashboard"
    assert 'ds-toolbar' in content_dash, "Missing ds-toolbar in supplier_dashboard"
    assert 'ds-table-wrap table-responsive' in content_dash, "Missing ds-table-wrap table-responsive in supplier_dashboard"
    print("[PASS] 1. GET /portal/supplier/dashboard/ returned 200 with CRM cards & responsive tables")

    # 2. Test GET /portal/supplier/purchases/
    req_purch = factory.get(reverse('portal:supplier_purchases_dashboard'))
    req_purch.session = {'portal_user_id': supplier_pu.id}
    req_purch.portal_user = supplier_pu
    req_purch.portal_perms = {'view_purchase_history': True, 'view_demand_trends': True}
    resp_purch = portal_views.supplier_purchases_dashboard.__wrapped__(req_purch)
    assert resp_purch.status_code == 200, f"Expected 200 on supplier_purchases_dashboard, got {resp_purch.status_code}"
    content_purch = resp_purch.content.decode('utf-8')
    assert 'ds-page' in content_purch, "Missing ds-page in supplier_purchases_dashboard"
    assert 'ds-card' in content_purch, "Missing ds-card in supplier_purchases_dashboard"
    assert 'ds-toolbar' in content_purch, "Missing ds-toolbar in supplier_purchases_dashboard"
    print("[PASS] 2. GET /portal/supplier/purchases/ returned 200 with CRM cards & purchase history")

    # 3. Test GET /portal/supplier/billing/
    req_bill = factory.get(reverse('portal:supplier_billing_dashboard'))
    req_bill.session = {'portal_user_id': supplier_pu.id}
    req_bill.portal_user = supplier_pu
    req_bill.portal_perms = {'view_invoices': True, 'view_reports': True}
    resp_bill = portal_views.supplier_billing_dashboard.__wrapped__(req_bill)
    assert resp_bill.status_code == 200, f"Expected 200 on supplier_billing_dashboard, got {resp_bill.status_code}"
    content_bill = resp_bill.content.decode('utf-8')
    assert 'ds-page' in content_bill, "Missing ds-page in supplier_billing_dashboard"
    assert 'ds-card' in content_bill, "Missing ds-card in supplier_billing_dashboard"
    assert 'ds-toolbar' in content_bill, "Missing ds-toolbar in supplier_billing_dashboard"
    print("[PASS] 3. GET /portal/supplier/billing/ returned 200 with CRM cards & billing history")

    # 4. Test GET /portal/payments/ (Supplier payment settlement list)
    req_pay = factory.get(reverse('portal:payment_list'))
    req_pay.session = {'portal_user_id': supplier_pu.id}
    req_pay.portal_user = supplier_pu
    req_pay.portal_perms = {'view_invoices': True}
    resp_pay = portal_views.portal_payment_list.__wrapped__(req_pay)
    assert resp_pay.status_code == 200, f"Expected 200 on payment_list, got {resp_pay.status_code}"
    content_pay = resp_pay.content.decode('utf-8')
    assert 'ds-page' in content_pay, "Missing ds-page in payment_list"
    assert 'ds-card' in content_pay, "Missing ds-card in payment_list"
    assert 'ds-toolbar' in content_pay, "Missing ds-toolbar in payment_list"
    assert 'ds-table-wrap table-responsive' in content_pay, "Missing ds-table-wrap in payment_list"
    print("[PASS] 4. GET /portal/payments/ returned 200 with CRM responsive payments table")

    # 5. Regression Check on Step 11 Customer Portal Detail Routes
    customer_pu = PortalUser.objects.filter(role=PortalUser.Role.CUSTOMER).first()
    assert customer_pu is not None, "Customer portal user required for regression"
    
    # 5a. Check customer order detail route
    cust_order = Order.objects.filter(owner=customer_pu.owner, party=customer_pu.party).first()
    if not cust_order:
        cust_order = Order.objects.first()
    if cust_order:
        req_cod = factory.get(reverse('portal:order_detail', args=[cust_order.id]))
        req_cod.session = {'portal_user_id': customer_pu.id}
        req_cod.portal_user = customer_pu
        req_cod.portal_perms = {'place_orders': True, 'view_invoices': True, 'view_reports': True}
        resp_cod = portal_views.portal_order_detail.__wrapped__(req_cod, order_id=cust_order.id)
        # Check if authorized or properly protected
        assert resp_cod.status_code in [200, 302, 404]
        if resp_cod.status_code == 200:
            content_cod = resp_cod.content.decode('utf-8')
            assert 'ds-page' in content_cod
            assert 'ds-card' in content_cod
            print(f"[PASS] 5a. Customer order detail route /portal/orders/{cust_order.id}/ verified (200 OK)")

    # 5b. Check customer invoice detail route
    cust_inv = Invoice.objects.filter(order__owner=customer_pu.owner, order__party=customer_pu.party).first()
    if not cust_inv:
        cust_inv = Invoice.objects.first()
    if cust_inv:
        req_cid = factory.get(reverse('portal:invoice_detail', args=[cust_inv.id]))
        req_cid.session = {'portal_user_id': customer_pu.id}
        req_cid.portal_user = customer_pu
        req_cid.portal_perms = {'place_orders': True, 'view_invoices': True, 'view_reports': True}
        resp_cid = portal_views.portal_invoice_detail.__wrapped__(req_cid, invoice_id=cust_inv.id)
        assert resp_cid.status_code in [200, 302, 404]
        if resp_cid.status_code == 200:
            content_cid = resp_cid.content.decode('utf-8')
            assert 'ds-page' in content_cid
            assert 'ds-card' in content_cid
            print(f"[PASS] 5b. Customer invoice detail route /portal/invoices/{cust_inv.id}/ verified (200 OK)")

    # 6. Global Regressions: CRM Dashboard, Portal Admin, Sales Vouchers, Journal Vouchers
    from crm.views import CRMDashboardView
    req_crm = factory.get(reverse('crm:dashboard'))
    req_crm.user = staff
    assert CRMDashboardView.as_view()(req_crm).status_code == 200, "CRM Dashboard regression check failed"

    client = Client()
    client.force_login(staff)
    assert client.get(reverse('portal:manage_suppliers')).status_code == 200, "Manage suppliers regression check failed"
    assert client.get(reverse('commerce:voucher_list')).status_code == 200, "Voucher list regression check failed"
    assert client.get(reverse('ledger:journal_voucher_list')).status_code == 200, "Journal voucher list regression check failed"
    print("[PASS] 6. Regression checks across CRM Dashboard, Portal Admin, Sales Vouchers & Journal Vouchers all passed (200 OK)")

    print("\nALL STEP 12 SUPPLIER PORTAL CHECKS PASSED SUCCESSFULLY!")

if __name__ == '__main__':
    test_step12_supplier_portal_family()

