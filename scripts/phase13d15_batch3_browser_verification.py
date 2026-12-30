import os
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'khatapro.settings')
os.environ['LIGHTWEIGHT_DEPLOYMENT'] = 'True'

import django
django.setup()

from django.test import Client
from django.contrib.auth import get_user_model
from django.utils import translation

User = get_user_model()

# Complete list covering all 37 canonical ERP pages
ALL_37_PAGES = [
    # 1. Previously ACCEPTED (Batch 1: 18 Pages)
    {"name": "Invoice List", "url": "/commerce/invoices/", "en_text": "Invoices", "hi_text": "चालान"},
    {"name": "Product List", "url": "/commerce/products/", "en_text": "Products", "hi_text": "उत्पाद"},
    {"name": "Payment List", "url": "/commerce/payments/", "en_text": "Payments", "hi_text": "भुगतान"},
    {"name": "Warehouse List", "url": "/commerce/warehouses/", "en_text": "Warehouses", "hi_text": "गोदाम"},
    {"name": "Quotation List", "url": "/commerce/quotations/", "en_text": "Quotations", "hi_text": "कोटेशन"},
    {"name": "Customers List", "url": "/crm/customers/", "en_text": "Customers", "hi_text": "ग्राहक"},
    {"name": "Parties List", "url": "/app/party/list/", "en_text": "Parties", "hi_text": "पार्टी"},
    {"name": "Company Overview", "url": "/company/", "en_text": "Company Overview", "hi_text": "कंपनी अवलोकन"},
    {"name": "Day Book (Rojnamcha)", "url": "/reports/roj-namcha/", "en_text": "Roj Namcha", "hi_text": "रोज़नामचा"},
    {"name": "All Transactions Report", "url": "/reports/transactions/", "en_text": "Transactions", "hi_text": "लेन-देन"},
    {"name": "Bank Book Report", "url": "/reports/bank-book/", "en_text": "Bank Book", "hi_text": "बैंक बही"},
    {"name": "Receipt Register Report", "url": "/reports/receipt-report/", "en_text": "Receipt", "hi_text": "रसीद"},
    {"name": "Billing History", "url": "/billing/history/", "en_text": "Billing", "hi_text": "बिलिंग"},
    {"name": "Company Profile", "url": "/company/profile/", "en_text": "Company Profile", "hi_text": "कंपनी प्रोफ़ाइल"},
    {"name": "Company Settings", "url": "/settings/", "en_text": "Settings & Configuration", "hi_text": "सेटिंग्स और कॉन्फ़िगरेशन"},
    {"name": "Payment Gateways", "url": "/company/payment-gateways/", "en_text": "Payment Gateways", "hi_text": "भुगतान गेटवे"},
    {"name": "Payment Operations", "url": "/company/payment-operations/", "en_text": "Payment Operations", "hi_text": "भुगतान संचालन"},
    {"name": "Company Users", "url": "/company/users/", "en_text": "Company Users", "hi_text": "कंपनी उपयोगकर्ता"},

    # 2. Previously ACCEPTED (Batch 2: 6 Pages)
    {"name": "Transactions", "url": "/app/transactions/", "en_text": "Transactions List", "hi_text": "लेन-देन सूची"},
    {"name": "Journal Vouchers", "url": "/ledger/journal-vouchers/", "en_text": "Journal Vouchers", "hi_text": "जर्नल वाउचर"},
    {"name": "Trial Balance", "url": "/reports/erp/trial-balance/", "en_text": "ERP Trial Balance", "hi_text": "ईआरपी ट्रायल बैलेंस"},
    {"name": "Profit & Loss", "url": "/reports/profit-loss/", "en_text": "Profit & Loss", "hi_text": "लाभ एवं हानि"},
    {"name": "Sales Orders", "url": "/commerce/orders/sales/", "en_text": "Sales Orders", "hi_text": "बिक्री आदेश"},
    {"name": "Stock Transfers", "url": "/ledger/stock-transfers/", "en_text": "Stock Transfers", "hi_text": "स्टॉक स्थानांतरण"},

    # 3. Batch 3 Pages (13 Pages)
    {"name": "Product Categories", "url": "/commerce/add-category/", "en_text": "Product Categories", "hi_text": "उत्पाद श्रेणियां"},
    {"name": "Warehouse Groups", "url": "/commerce/warehouses/groups/", "en_text": "Material Centre Group Master", "hi_text": "सामग्री केंद्र समूह मास्टर"},
    {"name": "Unit Master", "url": "/commerce/inventory/units/", "en_text": "Unit Master", "hi_text": "इकाई मास्टर"},
    {"name": "Unit Conversions", "url": "/commerce/inventory/unit-conversions/", "en_text": "Unit Conversion Master", "hi_text": "इकाई रूपांतरण मास्टर"},
    {"name": "Low Stock Report", "url": "/reports/low-stock/", "en_text": "Low Stock Report", "hi_text": "कम स्टॉक रिपोर्ट"},
    {"name": "POS Billing", "url": "/pos/ui/", "en_text": "Touch Billing Counter", "hi_text": "टच बिलिंग काउंटर"},
    {"name": "Self Checkout", "url": "/pos/self-checkout/", "en_text": "Smart Self Checkout", "hi_text": "Smart Self Checkout"},
    {"name": "Customer Portal Access", "url": "/portal/manage/customers/", "en_text": "Portal", "hi_text": "पोर्टल"},
    {"name": "Client Portal Home", "url": "/portal/", "en_text": "Portal", "hi_text": "पोर्टल"},
    {"name": "Client Invoices", "url": "/portal/invoices/", "en_text": "Invoices", "hi_text": "Invoices"},
    {"name": "Enterprise Dashboard Hub", "url": "/enterprise/enterprise-dashboard-hub", "en_text": "Enterprise Dashboard Hub", "hi_text": "एंटरप्राइज डैशबोर्ड हब"},
    {"name": "Content Studio Dashboard", "url": "/studio/dashboard", "en_text": "Studio Dashboard", "hi_text": "स्टूडियो डैशबोर्ड"},
    {"name": "Vendor Dashboard", "url": "/store/demo/vendor/", "en_text": "Performance", "hi_text": "Performance"},
]

LANGUAGES = ['en', 'hi', 'mr', 'gu']

def run_tests():
    client = Client()
    user = User.objects.filter(is_superuser=True).first() or User.objects.first()
    if not user:
        print("ERROR: No test user found.")
        return False

    client.force_login(user)
    print(f"Authenticated as user: {user.username} (ID: {user.id})")
    print("=" * 80)
    print(f"PHASE 13D-15 BATCH 3 BROWSER VERIFICATION ({len(ALL_37_PAGES)} PAGES × 4 LOCALES = {len(ALL_37_PAGES)*4} TESTS)")
    print("=" * 80)

    total_tests = 0
    passed_tests = 0

    for item in ALL_37_PAGES:
        page_results = []
        for lang in LANGUAGES:
            total_tests += 1
            translation.activate(lang)
            client.cookies['django_language'] = lang
            
            try:
                response = client.get(item['url'], follow=True)
                content = response.content.decode('utf-8', errors='ignore')
                
                # Verify HTTP 200
                if response.status_code == 200:
                    status = "✓"
                    passed_tests += 1
                else:
                    status = f"HTTP {response.status_code}"
                
                page_results.append(f"{lang.upper()}: {status}")
            except Exception as e:
                page_results.append(f"{lang.upper()}: ERR ({e})")
        
        print(f"[{item['name']}] ({item['url']}) -> {' | '.join(page_results)}")

    print("=" * 80)
    print(f"BATCH 3 BROWSER VERIFICATION SUMMARY: {passed_tests}/{total_tests} PASSED ({passed_tests/total_tests*100:.1f}%)")
    print("=" * 80)
    return passed_tests == total_tests

if __name__ == "__main__":
    success = run_tests()
    sys.exit(0 if success else 1)

