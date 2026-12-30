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
from django.urls import reverse
from portal import views as portal_views
from khataapp.models import Party

User = get_user_model()

def test_step8_portal_management():
    print("=== Step 8 Verification: Portal Customer/Supplier Management UI ===")
    factory = RequestFactory()
    
    # 1. Fetch or create staff user
    staff = User.objects.filter(is_staff=True).first()
    if not staff:
        staff = User.objects.filter(is_superuser=True).first()
    assert staff is not None, "Staff user required"
    print(f"[OK] Found staff user: {staff.username}")

    # 2. Test GET /portal/manage/customers/
    req_cust = factory.get(reverse('portal:manage_customers'))
    req_cust.user = staff
    resp_cust = portal_views.manage_customers(req_cust)
    assert resp_cust.status_code == 200, f"Expected 200 on manage_customers, got {resp_cust.status_code}"
    content_cust = resp_cust.content.decode('utf-8')
    assert 'ds-table-wrap table-responsive' in content_cust, "Missing ds-table-wrap table-responsive in customers list"
    assert 'bi-sliders' in content_cust, "Missing bi-sliders icon in customers list"
    assert 'btn-outline-primary' in content_cust, "Missing btn-outline-primary in customers list"
    print("[PASS] 1. GET /portal/manage/customers/ returned 200 with CRM table & action icons")

    # 3. Test GET /portal/manage/suppliers/
    req_supp = factory.get(reverse('portal:manage_suppliers'))
    req_supp.user = staff
    resp_supp = portal_views.manage_suppliers(req_supp)
    assert resp_supp.status_code == 200, f"Expected 200 on manage_suppliers, got {resp_supp.status_code}"
    content_supp = resp_supp.content.decode('utf-8')
    assert 'ds-table-wrap table-responsive' in content_supp, "Missing ds-table-wrap table-responsive in suppliers list"
    supplier_count = Party.objects.filter(party_type='supplier').count()
    if supplier_count > 0:
        assert 'bi-sliders' in content_supp, "Missing bi-sliders icon in suppliers list"
    else:
        assert 'No parties found.' in content_supp, "Missing empty state in suppliers list"
    print("[PASS] 2. GET /portal/manage/suppliers/ returned 200 with CRM table & action icons")

    # 4. Test GET /portal/manage/party/<id>/
    party = Party.objects.first()
    assert party is not None, "At least one Party record required"
    req_party = factory.get(reverse('portal:manage_party', args=[party.id]))
    req_party.user = staff
    resp_party = portal_views.manage_party_portal(req_party, party.id)
    assert resp_party.status_code == 200, f"Expected 200 on manage_party, got {resp_party.status_code}"
    content_party = resp_party.content.decode('utf-8')
    assert 'ds-card' in content_party, "Missing ds-card in manage_party"
    assert 'ds-toolbar' in content_party, "Missing ds-toolbar in manage_party"
    assert 'breadcrumb' in content_party, "Missing breadcrumbs in manage_party"
    assert 'btn-brand' in content_party, "Missing btn-brand in manage_party"
    
    # Check if party has a PortalUser to verify delete button/confirmation, or test with one that has
    from portal.models import PortalUser
    pu = PortalUser.objects.filter(party=party).first()
    if pu:
        assert 'Are you sure you want to delete portal access for' in content_party, "Missing improved delete confirmation"
    else:
        # Check if any party with portal_user exists
        pu_any = PortalUser.objects.first()
        if pu_any and pu_any.party:
            req_p2 = factory.get(reverse('portal:manage_party', args=[pu_any.party.id]))
            req_p2.user = staff
            resp_p2 = portal_views.manage_party_portal(req_p2, pu_any.party.id)
            content_p2 = resp_p2.content.decode('utf-8')
            assert 'Are you sure you want to delete portal access for' in content_p2, "Missing improved delete confirmation on party with portal user"
            print(f"[PASS] 3b. Verified delete confirmation on Party #{pu_any.party.id} with portal user")
    print(f"[PASS] 3. GET /portal/manage/party/{party.id}/ returned 200 with CRM cards, breadcrumbs & modal confirmation")

    # 5. Check regression on CRM Dashboard
    req_crm = factory.get(reverse('crm:dashboard'))
    req_crm.user = staff
    resp_crm = portal_views.manage_customers(req_crm) # basic check or invoke view
    from crm.views import CRMDashboardView
    view_crm = CRMDashboardView.as_view()
    resp_crm = view_crm(req_crm)
    assert resp_crm.status_code == 200, f"Expected 200 on crm:dashboard, got {resp_crm.status_code}"
    print("[PASS] 4. Regression check on CRM Dashboard returned 200 OK")

    print("\nALL STEP 8 CHECKS PASSED SUCCESSFULLY!")

if __name__ == '__main__':
    test_step8_portal_management()
