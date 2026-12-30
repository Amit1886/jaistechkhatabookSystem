import os, sys
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE_DIR)
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'khatapro.settings')

import django
django.setup()

from django.test import Client
from django.contrib.auth import get_user_model
from django.utils.translation import activate

User = get_user_model()
user = User.objects.filter(is_superuser=True).first()
if not user:
    user = User.objects.first()

print(f"Testing client with user: {user.username if user else 'None'}")

client = Client()
if user:
    client.force_login(user)

routes_to_test = [
    ('/reports/transactions/', 'All Transactions', 'सभी लेन-देन', 'सर्व व्यवहार', 'બધા વ્યવહારો'),
    ('/reports/roj-namcha/', 'Roj Namcha', 'रोज नामचा', 'रोज नामचा', 'રોજ નામચા'),
    ('/reports/bank-book/', 'Bank Book', 'बैंक बही (Bank Book)', 'बँक बुक', 'બેંક બુક'),
    ('/reports/receipt-report/', 'Receipt Report', 'रसीद रिपोर्ट', 'पावती अहवाल', 'રસીદ અહેવાલ'),
    ('/commerce/products/', 'Item (Product) Master', 'वस्तु (उत्पाद) मास्टर', 'वस्तू (उत्पादन) मास्टर', 'આઇટમ (પ્રોડક્ટ) માસ્ટર'),
    ('/commerce/warehouses/', 'Material Centre (Warehouse) List', 'सामग्री केंद्र (गोदाम) सूची', 'मटेरिअल सेंटर (वेअरहाऊस) यादी', 'મટીરીયલ સેન્ટર (વેરહાઉસ) યાદી'),
    ('/commerce/payments/', 'Payment List', 'भुगतान सूची', 'पेमेंट यादी', 'ચુકવણી યાદી'),
    ('/commerce/quotations/', 'Quotation List', 'कोटेशन सूची', 'कोटेशन यादी', 'ક્વોટેશન યાદી'),
    ('/crm/customers/', 'CRM Customers', 'सीआरएम ग्राहक', 'सीआरएम ग्राहक', 'સીઆરએમ ગ્રાહકો'),
    ('/app/parties/', 'Party List', 'पार्टी सूची', 'पार्टी यादी', 'પાર્ટી યાદી'),
    ('/billing/history/', 'Billing History', 'बिलिंग इतिहास', 'बिलिंग इतिहास', 'બિલિંગ ઇતિહાસ'),
    ('/company/', 'Company Overview', 'कंपनी अवलोकन', 'कंपनी आढावा', 'કંપની ઝાંખી'),
]

results = []
for url, en_expected, hi_expected, mr_expected, gu_expected in routes_to_test:
    # Test English
    client.cookies['django_language'] = 'en'
    res_en = client.get(url, HTTP_ACCEPT_LANGUAGE='en')
    en_body = res_en.content.decode('utf-8', errors='ignore')
    has_en = en_expected in en_body
    
    # Test Hindi
    client.cookies['django_language'] = 'hi'
    res_hi = client.get(url, HTTP_ACCEPT_LANGUAGE='hi')
    hi_body = res_hi.content.decode('utf-8', errors='ignore')
    has_hi = hi_expected in hi_body
    
    # Test Marathi
    client.cookies['django_language'] = 'mr'
    res_mr = client.get(url, HTTP_ACCEPT_LANGUAGE='mr')
    mr_body = res_mr.content.decode('utf-8', errors='ignore')
    has_mr = mr_expected in mr_body
    
    # Test Gujarati
    client.cookies['django_language'] = 'gu'
    res_gu = client.get(url, HTTP_ACCEPT_LANGUAGE='gu')
    gu_body = res_gu.content.decode('utf-8', errors='ignore')
    has_gu = gu_expected in gu_body
    
    status_str = f"EN:{'✓' if has_en else '✗'} HI:{'✓' if has_hi else '✗'} MR:{'✓' if has_mr else '✗'} GU:{'✓' if has_gu else '✗'}"
    print(f"{url:30} [{res_hi.status_code}] -> {status_str}")
    results.append({
        'url': url,
        'status_code': res_hi.status_code,
        'en': has_en,
        'hi': has_hi,
        'mr': has_mr,
        'gu': has_gu
    })

all_passed = all(r['hi'] and r['mr'] and r['gu'] for r in results)
print(f"\nUniversal Multilingual Verification: {'ALL PASSED ✓' if all_passed else 'SOME FAILED ✗'}")

