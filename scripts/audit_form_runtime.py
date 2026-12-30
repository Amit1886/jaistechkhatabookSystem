import sys, os, json
from pathlib import Path

BASE_DIR = Path('jaistechkhatabookSystem').resolve()
sys.path.insert(0, str(BASE_DIR))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'khatapro.settings')
os.environ['LIGHTWEIGHT_DEPLOYMENT'] = 'True'
import django
django.setup()

import accounts.forms
import crm.forms
import khataapp.forms
import storefront.forms
import sms_center.forms
import smart_bi.forms
import procurement.forms

from django.utils import translation

classes = [
    (accounts.forms.SignupForm, 'SignupForm'),
    (accounts.forms.AgentSignupForm, 'AgentSignupForm'),
    (accounts.forms.LoginForm, 'LoginForm'),
    (accounts.forms.UserProfileForm, 'UserProfileForm'),
    (crm.forms.CustomerCreateForm, 'CustomerCreateForm'),
    (khataapp.forms.PartyForm, 'PartyForm'),
    (storefront.forms.CheckoutForm, 'CheckoutForm'),
    (storefront.forms.VendorProductCreateForm, 'VendorProductCreateForm'),
    (sms_center.forms.AutoSMSToggleForm, 'AutoSMSToggleForm'),
    (smart_bi.forms.FestivalCampaignForm, 'FestivalCampaignForm'),
    (procurement.forms.SupplierPriceUploadForm, 'SupplierPriceUploadForm'),
]

locales = ['en', 'hi', 'mr', 'gu']

total_fields_count = 0
passed_fields = 0
failed_fields = 0
audit_results = {}

for cls, name in classes:
    form = cls()
    field_names = list(form.fields.keys())
    total_fields_count += len(field_names)
    audit_results[name] = {'count': len(field_names), 'fields': {}}
    for f_name in field_names:
        f_obj = form.fields[f_name]
        f_info = {
            'required': f_obj.required,
            'label': {},
            'help_text': {},
            'choices': {}
        }
        has_error = False
        for loc in locales:
            translation.activate(loc)
            try:
                lbl = str(f_obj.label) if f_obj.label else ''
                hlp = str(f_obj.help_text) if f_obj.help_text else ''
                f_info['label'][loc] = lbl
                f_info['help_text'][loc] = hlp
                if hasattr(f_obj, 'choices') and f_obj.choices:
                    ch_eval = []
                    for k, v in list(f_obj.choices)[:4]:
                        ch_eval.append((str(k), str(v)))
                    f_info['choices'][loc] = ch_eval
            except Exception as e:
                has_error = True
                f_info['error'] = str(e)
        if has_error:
            failed_fields += 1
        else:
            passed_fields += 1
        audit_results[name]['fields'][f_name] = f_info

print(f"Total form classes: {len(classes)}")
print(f"Total fields tested: {total_fields_count}")
print(f"Passed fields: {passed_fields}")
print(f"Failed fields: {failed_fields}")

for name, data in audit_results.items():
    cnt = data['count']
    print(f"  {name:25}: {cnt} fields")

with open('jaistechkhatabookSystem/scripts/form_runtime_audit_results.json', 'w', encoding='utf-8') as f:
    json.dump({
        'total_classes': len(classes),
        'total_fields': total_fields_count,
        'passed': passed_fields,
        'failed': failed_fields,
        'classes': audit_results
    }, f, indent=2, ensure_ascii=False)

