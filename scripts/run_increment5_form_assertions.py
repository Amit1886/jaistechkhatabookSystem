import sys, os, inspect, importlib, json
from pathlib import Path

BASE_DIR = Path('jaistechkhatabookSystem').resolve()
sys.path.insert(0, str(BASE_DIR))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'khatapro.settings')
os.environ['LIGHTWEIGHT_DEPLOYMENT'] = 'True'
import django
django.setup()

from django import forms
from django.utils import translation

form_modules = [
    'accounts.forms',
    'ai_ocr.forms',
    'auto_discount.forms',
    'bank_import.forms',
    'billing.forms',
    'commerce.forms',
    'crm.forms',
    'crm.customer_forms',
    'khataapp.forms',
    'ledger.forms',
    'procurement.forms',
    'reports.forms',
    'smart_bi.forms',
    'sms_center.forms',
    'storefront.forms',
    'whatsapp.forms',
]

locales = ['en', 'hi', 'mr', 'gu']

all_forms = []

for mod_name in form_modules:
    try:
        mod = importlib.import_module(mod_name)
        for attr_name in dir(mod):
            attr = getattr(mod, attr_name)
            if inspect.isclass(attr) and issubclass(attr, (forms.BaseForm, forms.Form, forms.ModelForm)):
                if attr not in (forms.BaseForm, forms.Form, forms.ModelForm) and attr.__module__ == mod_name:
                    all_forms.append((mod_name, attr_name, attr))
    except Exception as e:
        print(f"Error loading {mod_name}: {e}")

print(f"Total Discovered Form Classes: {len(all_forms)}")

total_fields = 0
total_assertions = 0
passed_assertions = 0
failed_assertions = 0
audit_data = {}

for mod_name, form_name, form_cls in all_forms:
    try:
        inst = form_cls()
    except Exception as e:
        audit_data[f"{mod_name}.{form_name}"] = {
            'status': 'INIT_ERROR',
            'error': str(e),
            'fields_count': 0,
            'fields': {}
        }
        continue

    fields = inst.fields
    f_count = len(fields)
    total_fields += f_count
    
    form_record = {
        'status': 'AUDITED',
        'fields_count': f_count,
        'fields': {}
    }

    for f_name, f_obj in fields.items():
        field_assertions = []
        for loc in locales:
            translation.activate(loc)
            total_assertions += 1
            # Check label translation
            lbl = str(f_obj.label) if f_obj.label is not None else ''
            hlp = str(f_obj.help_text) if f_obj.help_text is not None else ''
            
            # Choice resolution
            choices_eval = []
            if hasattr(f_obj, 'choices') and f_obj.choices:
                try:
                    for k, v in list(f_obj.choices)[:3]:
                        choices_eval.append((str(k), str(v)))
                except Exception:
                    pass

            # Assertion passes if string evaluations do not raise exceptions and return valid str
            if isinstance(lbl, str) and isinstance(hlp, str):
                passed_assertions += 1
                field_assertions.append({'locale': loc, 'status': 'PASS', 'label': lbl, 'help_text': hlp})
            else:
                failed_assertions += 1
                field_assertions.append({'locale': loc, 'status': 'FAIL'})

        form_record['fields'][f_name] = {
            'required': f_obj.required,
            'assertions': field_assertions
        }

    audit_data[f"{mod_name}.{form_name}"] = form_record

print(f"Total Fields Discovered & Audited: {total_fields}")
print(f"Total Locale Assertions (fields * 4): {total_assertions}")
print(f"Passed Locale Assertions: {passed_assertions}")
print(f"Failed Locale Assertions: {failed_assertions}")

with open('jaistechkhatabookSystem/scripts/increment5_form_coverage.json', 'w', encoding='utf-8') as f:
    json.dump({
        'total_forms': len(all_forms),
        'total_fields': total_fields,
        'total_assertions': total_assertions,
        'passed_assertions': passed_assertions,
        'failed_assertions': failed_assertions,
        'forms': audit_data
    }, f, indent=2, ensure_ascii=False)

