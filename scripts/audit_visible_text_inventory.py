import os
import sys

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

os.environ['LIGHTWEIGHT_DEPLOYMENT'] = 'True'
os.environ['DJANGO_SETTINGS_MODULE'] = 'khatapro.settings'

import django
django.setup()

from django.test import Client
from django.contrib.auth import get_user_model
from html.parser import HTMLParser
import re

class TextExtractParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.texts = set()
        self.in_ignored_tag = False
        self.ignored_tags = {"script", "style", "meta", "noscript", "link"}

    def handle_starttag(self, tag, attrs):
        if tag.lower() in self.ignored_tags:
            self.in_ignored_tag = True

    def handle_endtag(self, tag):
        if tag.lower() in self.ignored_tags:
            self.in_ignored_tag = False

    def handle_data(self, data):
        if not self.in_ignored_tag:
            s = data.strip()
            if len(s) > 1 and not re.match(r"^[\d\s\.,;:/\-_#\(\)]+$", s):
                self.texts.add(s)

def extract_meaningful_text(html_content):
    parser = TextExtractParser()
    try:
        parser.feed(html_content)
    except Exception:
        pass
    return parser.texts

User = get_user_model()
client = Client()
user = User.objects.filter(is_superuser=True).first()
client.force_login(user)

portal_routes = [
    ("1_superadmin", "/superadmin/"),
    ("2_admin_portal", "/settings/center/"),
    ("3_ecc", "/enterprise/enterprise-dashboard-hub"),
    ("4_client_portal", "/portal/manage/customers/"),
    ("5_core_erp", "/"),
    ("6_customer_mgmt", "/crm/customers/"),
    ("7_supplier_mgmt", "/app/party/list/?type=supplier"),
    ("8_vendor_mgmt", "/store/demo/vendor/"),
    ("9_products_inventory", "/commerce/products/"),
    ("10_billing_invoices", "/commerce/invoices/"),
    ("11_pos_kiosk", "/pos/"),
    ("12_content_studio", "/studio/dashboard"),
    ("13_video_studio", "/video-studio/"),
    ("14_orders_payments", "/commerce/payments/"),
    ("15_reports_ledger", "/reports/roj-namcha/")
]

languages = ["en", "hi", "mr", "gu"]

print("=== AUDITING VISIBLE TEXT ACROSS 15 PORTALS & 4 LANGUAGES ===")

results = {}
for lang in languages:
    client.post("/i18n/setlang/", {"language": lang, "next": "/"})
    lang_inventory = {}
    print(f"\nScanning Language: [{lang.upper()}]")
    for name, url in portal_routes:
        resp = client.get(url, follow=True)
        text_set = extract_meaningful_text(resp.content.decode("utf-8", errors="ignore"))
        lang_inventory[name] = text_set
        print(f"  {name:25} -> {len(text_set)} visible strings extracted.")
    results[lang] = lang_inventory

# Compare Hindi/Marathi/Gujarati against English to find strings that remained English
for lang in ["hi", "mr", "gu"]:
    print(f"\n=======================================================")
    print(f"LANGUAGE ANALYSIS: {lang.upper()} vs EN")
    print(f"=======================================================")
    total_en_strings = 0
    total_translated_strings = 0
    untranslated_candidates = set()

    for name, url in portal_routes:
        en_set = results["en"][name]
        target_set = results[lang][name]
        
        # Identical strings that are in English and still appear unchanged in target language
        overlap = en_set.intersection(target_set)
        # Strings that appeared in target_set but NOT in en_set are translated!
        translated = target_set - en_set
        
        total_en_strings += len(en_set)
        total_translated_strings += len(translated)
        
        # Filter English-only strings in overlap (ignoring brand names like Billentra, JaisTech, CRM, POS, GST, etc.)
        for s in overlap:
            if re.search(r"[a-zA-Z]", s) and not re.search(r"[\u0900-\u097F\u0A80-\u0AFF]", s):
                if s not in ["Billentra", "JaisTech", "ERP", "CRM", "POS", "GST", "ID", "API", "SMS", "AI", "PDF", "URL"]:
                    untranslated_candidates.add(s)

    print(f"Total English strings across portals: {total_en_strings}")
    print(f"Total Translated strings rendered in {lang.upper()}: {total_translated_strings}")
    print(f"Candidate untranslated strings: {len(untranslated_candidates)}")
    with open(f"scripts/untranslated_{lang}.txt", "w", encoding="utf-8") as f:
        for u in sorted(untranslated_candidates):
            f.write(u + "\n")
