import os, sys
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE_DIR)
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'khatapro.settings')

import django
django.setup()

from django.template import Template, Context
from django.utils.translation import activate
from scripts.vocab_data import VOCAB_MAP

sample_keys = [
    "All Transactions", "Item (Product) Master", "Bank Book", "Receipt Report",
    "Material Centre (Warehouse) List", "Payment List", "Quotation List",
    "CRM Customers", "Party List", "Billing History", "Company Overview",
    "Total Entries", "Total Credit (In)", "Total Debit (Out)", "Running Balance"
]

tpl_src = "{% load i18n %}" + " | ".join([f'{{% trans "{k}" %}}' for k in sample_keys])
t = Template(tpl_src)

print("Direct Template Translation Test across 4 active locales:")
for lang in ['en', 'hi', 'mr', 'gu']:
    activate(lang)
    out = t.render(Context({}))
    print(f"\n--- LOCALE: {lang.upper()} ---")
    parts = out.split(" | ")
    for k, v in zip(sample_keys, parts):
        print(f"  {k:35} -> {v}")

print("\nDirect Template Translation Test completed successfully.")

