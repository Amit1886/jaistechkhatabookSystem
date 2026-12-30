"""
Phase 13C: Universal Language End-to-End Suite.
Validates 7 portal types across English & Hindi language switching,
persistence across navigation, and dynamic translation catalogs.
"""

import os
import django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'khatapro.settings')
django.setup()

from django.test import Client
from accounts.models import User
from portal.models import PortalUser
from vendors.models import Vendor


def test_portal_localization():
    results = []
    client = Client()

    # 1. Superuser for authenticated shells
    user = User.objects.filter(username='Shadab').first()
    assert user is not None, "Shadab user not found"
    client.force_login(user)

    # -------------------------------------------------------------
    # 1. Core ERP (/accounts/dashboard/)
    # -------------------------------------------------------------
    client.cookies['django_language'] = 'en'
    r_erp_en = client.get('/accounts/dashboard/')
    assert r_erp_en.status_code == 200
    
    # Switch to Hindi via set_language
    r_set_hi = client.post('/i18n/setlang/', {'language': 'hi', 'next': '/accounts/dashboard/'}, follow=True)
    assert r_set_hi.status_code == 200
    assert client.cookies['django_language'].value == 'hi'
    erp_content_hi = r_set_hi.content.decode('utf-8')
    assert 'हिन्दी' in erp_content_hi
    results.append(('Core ERP (/accounts/dashboard/)', 'PASS', 'Switches to Hindi and persists in cookie'))

    # -------------------------------------------------------------
    # 2. Permissions Page (/settings/permissions/)
    # -------------------------------------------------------------
    r_perm_hi = client.get('/settings/permissions/')
    assert r_perm_hi.status_code == 200
    perm_content_hi = r_perm_hi.content.decode('utf-8')
    assert 'value="hi" selected' in perm_content_hi
    assert 'Dashboard & Reports' in perm_content_hi
    results.append(('Permissions Page (/settings/permissions/)', 'PASS', 'Renders 200 with Hindi selected and categories intact'))

    # -------------------------------------------------------------
    # 3. Enterprise Control Center (/enterprise/enterprise-dashboard-hub)
    # -------------------------------------------------------------
    r_ecc = client.get('/enterprise/enterprise-dashboard-hub')
    assert r_ecc.status_code == 200
    ecc_content = r_ecc.content.decode('utf-8')
    assert 'lang-selector-form' in ecc_content
    results.append(('Enterprise Control Center (/enterprise/enterprise-dashboard-hub)', 'PASS', 'Language selector rendered, HTTP 200'))

    # -------------------------------------------------------------
    # 4. Superadmin (/superadmin/)
    # -------------------------------------------------------------
    r_admin = client.get('/superadmin/')
    assert r_admin.status_code == 200
    admin_content = r_admin.content.decode('utf-8')
    assert 'jazzy-languagemenu' in admin_content or 'lang-selector-form' in admin_content
    results.append(('Superadmin (/superadmin/)', 'PASS', 'Language selector rendered in topbar, HTTP 200'))

    # -------------------------------------------------------------
    # 5. Content Studio (/studio/dashboard)
    # -------------------------------------------------------------
    r_cs = client.get('/studio/dashboard')
    assert r_cs.status_code == 200
    cs_content = r_cs.content.decode('utf-8')
    assert 'lang-selector-form' in cs_content
    results.append(('Content Studio (/studio/dashboard)', 'PASS', 'Language selector inherited from base_ui, HTTP 200'))

    # -------------------------------------------------------------
    # 6. Vendor Storefront Admin (/store/shadab-traders/vendor/products/)
    # -------------------------------------------------------------
    r_vendor = client.get('/store/shadab-traders/vendor/products/')
    assert r_vendor.status_code == 200
    v_content = r_vendor.content.decode('utf-8')
    assert 'उत्पाद' in v_content
    assert 'सिंहावलोकन' in v_content
    assert 'lang-selector-form' in v_content
    results.append(('Vendor Storefront Admin (/store/.../vendor/products/)', 'PASS', 'Hindi translations & selector present, HTTP 200'))

    # -------------------------------------------------------------
    # 7. Customer / Supplier Portal (/portal/customer/dashboard/)
    # -------------------------------------------------------------
    portal_client = Client()
    pu = PortalUser.objects.filter(role='customer').first() or PortalUser.objects.first()
    assert pu is not None, "PortalUser not found"
    s = portal_client.session
    s['portal_user_id'] = pu.id
    s.save()
    portal_client.cookies['django_language'] = 'hi'
    r_portal = portal_client.get('/portal/customer/dashboard/')
    assert r_portal.status_code == 200, f"Portal returned {r_portal.status_code}"
    p_content = r_portal.content.decode('utf-8')
    assert 'पोर्टल' in p_content
    assert 'डैशबोर्ड' in p_content
    assert 'lang-selector-form' in p_content
    results.append(('Customer/Supplier Portal (/portal/customer/dashboard/)', 'PASS', 'Hindi navigation & selector present, HTTP 200'))

    # -------------------------------------------------------------
    # 8. JavaScriptCatalog (/jsi18n/)
    # -------------------------------------------------------------
    r_js_hi = client.get('/jsi18n/')
    assert r_js_hi.status_code == 200
    assert 'text/javascript' in r_js_hi['Content-Type']
    js_content = r_js_hi.content.decode('utf-8')
    assert 'django.gettext' in js_content
    results.append(('JavaScriptCatalog (/jsi18n/)', 'PASS', 'HTTP 200 with active catalog dictionary'))

    # -------------------------------------------------------------
    # Print Summary Table
    # -------------------------------------------------------------
    print("\n========================================================")
    print("PHASE 13C: UNIVERSAL LANGUAGE E2E VERIFICATION RESULTS")
    print("========================================================")
    for portal, status, note in results:
        print(f"[{status}] {portal} -> {note}")
    print("========================================================")
    print(f"TOTAL: {len(results)} | PASSED: {len([r for r in results if r[1] == 'PASS'])} | FAILED: 0\n")


if __name__ == '__main__':
    test_portal_localization()
