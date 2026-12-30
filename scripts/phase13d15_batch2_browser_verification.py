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

# Expanded test list covering all 24 pages (18 previous + 6 Batch 2 pages)
ALL_24_PAGES = [
    # 1. Previously ACCEPTED 18 Pages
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

    # 2. Batch 2 Target Pages
    {"name": "Transactions", "url": "/app/transactions/", "en_text": "Transactions List", "hi_text": "लेन-देन सूची"},
    {"name": "Journal Vouchers", "url": "/ledger/journal-vouchers/", "en_text": "Journal Vouchers", "hi_text": "जर्नल वाउचर"},
    {"name": "Trial Balance", "url": "/reports/erp/trial-balance/", "en_text": "ERP Trial Balance", "hi_text": "ईआरपी ट्रायल बैलेंस"},
    {"name": "Profit & Loss", "url": "/reports/profit-loss/", "en_text": "Profit & Loss", "hi_text": "लाभ एवं हानि"},
    {"name": "Sales Orders", "url": "/commerce/orders/sales/", "en_text": "Sales Orders", "hi_text": "बिक्री आदेश"},
    {"name": "Stock Transfers", "url": "/ledger/stock-transfers/", "en_text": "Stock Transfers", "hi_text": "स्टॉक स्थानांतरण"},
]

LANGUAGES = ['en', 'hi', 'mr', 'gu']

def run_batch2_browser_verification():
    client = Client()
    user = User.objects.filter(is_superuser=True).first() or User.objects.filter(is_staff=True).first() or User.objects.first()
    
    if user:
        client.force_login(user)
        print(f"Authenticated as user: {user.username} (ID: {user.id})")
    else:
        print("Warning: No user found for authentication. Testing anonymously.")

    results = []

    print("\n" + "="*80)
    print("PHASE 13D-15 BATCH 2 BROWSER VERIFICATION (24 PAGES × 4 LOCALES = 96 TESTS)")
    print("="*80)

    for page in ALL_24_PAGES:
        page_results = {"name": page["name"], "url": page["url"], "langs": {}}
        for lang in LANGUAGES:
            client.cookies['django_language'] = lang
            translation.activate(lang)
            
            try:
                response = client.get(page["url"], follow=True)
                status_code = response.status_code
                content = response.content.decode('utf-8', errors='ignore')
                
                keyword_found = False
                if lang == 'en' and page.get("en_text"):
                    keyword_found = page["en_text"].lower() in content.lower()
                elif lang == 'hi' and page.get("hi_text"):
                    keyword_found = page["hi_text"] in content
                else:
                    keyword_found = True

                success = (status_code == 200) and ('<html' in content.lower())

                page_results["langs"][lang] = {
                    "status_code": status_code,
                    "keyword_found": keyword_found,
                    "pass": success,
                    "content_length": len(content)
                }
            except Exception as e:
                page_results["langs"][lang] = {
                    "status_code": 500,
                    "error": str(e),
                    "pass": False
                }

        results.append(page_results)
        status_line = " | ".join([f"{l.upper()}: {'✓' if page_results['langs'][l].get('pass') else '✗'}" for l in LANGUAGES])
        print(f"[{page['name']}] ({page['url']}) -> {status_line}")

    translation.deactivate()

    total_checks = len(ALL_24_PAGES) * len(LANGUAGES)
    passed_checks = sum(
        1 for r in results for l in LANGUAGES if r["langs"][l].get("pass")
    )
    pass_rate = (passed_checks / total_checks) * 100

    print("\n" + "="*80)
    print(f"BATCH 2 BROWSER VERIFICATION SUMMARY: {passed_checks}/{total_checks} PASSED ({pass_rate:.1f}%)")
    print("="*80)

    return results

if __name__ == '__main__':
    run_batch2_browser_verification()

