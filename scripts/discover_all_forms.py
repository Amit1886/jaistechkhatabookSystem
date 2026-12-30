import sys, os, inspect, importlib
from pathlib import Path

BASE_DIR = Path('jaistechkhatabookSystem').resolve()
sys.path.insert(0, str(BASE_DIR))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'khatapro.settings')
os.environ['LIGHTWEIGHT_DEPLOYMENT'] = 'True'
import django
django.setup()

from django import forms
from django.utils import translation

# Target apps containing forms
form_modules = [
    'accounts.forms',
    'ai_ocr.forms',
    'auto_discount.forms',
    'bank_import.forms',
    'billing.forms',
    'commerce.forms',
    'crm.forms',
    'crm.customer_forms',
    'gst_core.forms',
    'khataapp.forms',
    'ledger.forms',
    'procurement.forms',
    'reports.forms',
    'smart_bi.forms',
    'sms_center.forms',
    'storefront.forms',
    'whatsapp.forms',
]

discovered_forms = []

for mod_name in form_modules:
    try:
        mod = importlib.import_module(mod_name)
        for attr_name in dir(mod):
            attr = getattr(mod, attr_name)
            if inspect.isclass(attr) and issubclass(attr, (forms.BaseForm, forms.Form, forms.ModelForm)):
                # Avoid bare base forms
                if attr not in (forms.BaseForm, forms.Form, forms.ModelForm):
                    # Check if defined in this module
                    if attr.__module__ == mod_name:
                        discovered_forms.append((mod_name, attr_name, attr))
    except Exception as e:
        print(f"Error importing {mod_name}: {e}")

print(f"Total discovered forms: {len(discovered_forms)}")
total_fields = 0
locales = ['en', 'hi', 'mr', 'gu']

results = []

for mod_name, form_name, form_cls in discovered_forms:
    try:
        # Instantiate without arguments
        inst = form_cls()
        fields = inst.fields
        f_count = len(fields)
        total_fields += f_count
        results.append({
            'module': mod_name,
            'name': form_name,
            'fields_count': f_count,
            'field_names': list(fields.keys()),
            'status': 'INSTANTIATED'
        })
    except Exception as e:
        results.append({
            'module': mod_name,
            'name': form_name,
            'fields_count': 0,
            'field_names': [],
            'status': f'ERROR: {e}'
        })

print(f"Total fields across instantiated forms: {total_fields}")
for r in results:
    print(f"{r['module']:20} | {r['name']:30} | {r['fields_count']:3} fields | {r['status']}")

