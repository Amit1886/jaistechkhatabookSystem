import os, sys
sys.path.insert(0, r'C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem')
os.environ['DJANGO_SETTINGS_MODULE'] = 'khatapro.settings'
os.environ['LIGHTWEIGHT_DEPLOYMENT'] = 'True'
import django
django.setup()
from django.test import Client
from django.contrib.auth import get_user_model

User = get_user_model()
u = User.objects.filter(is_superuser=True).first()

portals = [
    ("Core ERP (Dashboard)", "/dashboard/calendar/"),
    ("Core ERP (Invoices)", "/commerce/invoices/"),
    ("Core ERP (Company Profile)", "/company/profile/"),
    ("Customer/Supplier Portal", "/portal/invoices/"),
    ("Enterprise Control Center", "/enterprise/enterprise-dashboard-hub"),
    ("Vendor Storefront", "/store/demo/vendor/"),
    ("Content Studio", "/studio/dashboard"),
]

print("======================================================================")
print("PHASE 13C: PORTAL-WIDE LANGUAGE SWITCHING & PERSISTENCE VERIFICATION")
print("======================================================================")

for portal_name, url in portals:
    print(f"\n--- Testing Portal: {portal_name} ({url}) ---")
    c = Client()
    c.force_login(u)
    
    # 1. English initial request
    res_en = c.get(url)
    status_en = res_en.status_code
    lang_en = res_en.headers.get('Content-Language', 'none')
    
    # 2. Switch to Hindi via /i18n/setlang/
    res_switch = c.post('/i18n/setlang/', {'language': 'hi', 'next': url})
    switch_status = res_switch.status_code
    
    # 3. Hindi request
    res_hi = c.get(url)
    status_hi = res_hi.status_code
    lang_hi = res_hi.headers.get('Content-Language', 'none')
    content_hi = res_hi.content.decode('utf-8', errors='ignore')
    
    # Check language indicator & translation presence
    dropdown_selected_hi = ('value="hi" selected' in content_hi) or ('selected>हिन्दी<' in content_hi) or ('selected="selected">हिन्दी<' in content_hi)
    has_hindi_chars = any(ord(char) >= 0x0900 and ord(char) <= 0x097F for char in content_hi)
    
    print(f"  EN GET: {status_en} (Content-Language: {lang_en})")
    print(f"  Switch POST: {switch_status} -> {res_switch.headers.get('Location')}")
    print(f"  HI GET: {status_hi} (Content-Language: {lang_hi})")
    print(f"  Dropdown indicates Hindi: {dropdown_selected_hi}")
    print(f"  Rendered DOM contains Hindi characters: {has_hindi_chars}")
