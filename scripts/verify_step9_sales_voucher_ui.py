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
from commerce import views as commerce_views
from commerce.models import Invoice, Order
from khataapp.models import Party

User = get_user_model()

def test_step9_sales_voucher_family():
    print("=== Step 9 Verification: Sales Voucher Page Family UI Standardization ===")
    
    staff = User.objects.filter(is_staff=True).first()
    if not staff:
        staff = User.objects.filter(is_superuser=True).first()
    assert staff is not None, "Staff user required"
    print(f"[OK] Found staff user: {staff.username}")

    client = Client()
    client.force_login(staff)

    # 1. Test GET /commerce/sales/voucher/list/
    url_list = reverse('commerce:voucher_list')
    resp_list = client.get(url_list)
    assert resp_list.status_code == 200, f"Expected 200 on voucher_list, got {resp_list.status_code}"
    content_list = resp_list.content.decode('utf-8')
    assert 'ds-card' in content_list, "Missing ds-card in voucher_list"
    assert 'ds-toolbar' in content_list, "Missing ds-toolbar in voucher_list"
    assert 'ds-table-wrap table-responsive' in content_list, "Missing ds-table-wrap in voucher_list"
    
    # Check if any voucher matches the view filter, or verify partial template rendering directly
    from django.template.loader import render_to_string
    sample_invoices = Invoice.objects.select_related("order", "order__party").all()[:3]
    rendered_rows = render_to_string("commerce/partials/voucher_list_rows.html", {"invoices": sample_invoices})
    assert 'bi-eye' in rendered_rows, "Missing bi-eye view icon in voucher_list_rows"
    assert 'bi-printer' in rendered_rows, "Missing bi-printer receipt icon in voucher_list_rows"
    assert 'bi-cash' in rendered_rows, "Missing bi-cash add-payment icon in voucher_list_rows"
    print("[PASS] 1. GET /commerce/sales/voucher/list/ returned 200 with CRM table, clickable links & square outline action buttons")

    # 2. Test GET /commerce/sales/voucher/create/ (Blank voucher)
    url_create = reverse('commerce:sales_voucher_create')
    resp_create = client.get(url_create)
    assert resp_create.status_code == 200, f"Expected 200 on sales_voucher_create, got {resp_create.status_code}"
    content_create = resp_create.content.decode('utf-8')
    assert 'ds-page' in content_create, "Missing ds-page in sales_voucher_create"
    assert 'ds-card' in content_create, "Missing ds-card in sales_voucher_create"
    assert 'ds-toolbar' in content_create, "Missing ds-toolbar in sales_voucher_create"
    assert 'btn-brand' in content_create, "Missing btn-brand in sales_voucher_create"
    assert 'btn-brand-outline' in content_create, "Missing btn-brand-outline in sales_voucher_create"
    print("[PASS] 2. GET /commerce/sales/voucher/create/ returned 200 with CRM form cards and brand buttons")

    # 3. Test GET /commerce/sales/voucher/entry/ (Quick voucher entry)
    url_entry = reverse('commerce:sales_voucher_quick_create')
    resp_entry = client.get(url_entry)
    assert resp_entry.status_code == 200, f"Expected 200 on sales_voucher_quick_create, got {resp_entry.status_code}"
    content_entry = resp_entry.content.decode('utf-8')
    assert 'ds-page' in content_entry, "Missing ds-page in sales_voucher_quick_create"
    assert 'ds-card' in content_entry, "Missing ds-card in sales_voucher_quick_create"
    assert 'ds-toolbar' in content_entry, "Missing ds-toolbar in sales_voucher_quick_create"
    assert 'btn-brand-outline' in content_entry, "Missing btn-brand-outline in sales_voucher_quick_create"
    print("[PASS] 3. GET /commerce/sales/voucher/entry/ returned 200 with CRM toolbar and tokens")

    # 4. Check Detail Navigation & Links
    inv = Invoice.objects.filter(order__owner=staff).first()
    if not inv:
        inv = Invoice.objects.first()
    if inv:
        url_view = reverse('commerce:invoice_view', args=[inv.id])
        resp_view = client.get(url_view)
        assert resp_view.status_code == 200, f"Expected 200 on invoice_view #{inv.id}"
        print(f"[PASS] 4. Verified invoice view navigation on Invoice #{inv.id} returned 200 OK")

    # 5. Check Step 8 & CRM Dashboard Regression
    from crm.views import CRMDashboardView
    factory = RequestFactory()
    req_crm = factory.get(reverse('crm:dashboard'))
    req_crm.user = staff
    resp_crm = CRMDashboardView.as_view()(req_crm)
    assert resp_crm.status_code == 200, f"Expected 200 on crm:dashboard, got {resp_crm.status_code}"
    
    # Check portal manage customers
    from portal import views as portal_views
    req_cust = factory.get(reverse('portal:manage_customers'))
    req_cust.user = staff
    resp_cust = portal_views.manage_customers(req_cust)
    assert resp_cust.status_code == 200, f"Expected 200 on portal:manage_customers, got {resp_cust.status_code}"
    print("[PASS] 5. Regression checks on CRM Dashboard and Step 8 Portal Management passed (200 OK)")

    print("\nALL STEP 9 SALES VOUCHER CHECKS PASSED SUCCESSFULLY!")

if __name__ == '__main__':
    test_step9_sales_voucher_family()

