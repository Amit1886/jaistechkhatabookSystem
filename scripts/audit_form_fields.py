import os, sys, json
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'khatapro.settings')
os.environ['LIGHTWEIGHT_DEPLOYMENT'] = 'True'
import django
django.setup()

from accounts.forms import SignupForm, AgentSignupForm, LoginForm, UserProfileForm
from crm.forms import CustomerCreateForm
from khataapp.forms import PartyForm
from storefront.forms import CheckoutForm, VendorProductCreateForm
from sms_center.forms import AutoSMSToggleForm
from smart_bi.forms import FestivalCampaignForm
from procurement.forms import SupplierPriceUploadForm

forms_list = [
    ("SignupForm", SignupForm),
    ("AgentSignupForm", AgentSignupForm),
    ("LoginForm", LoginForm),
    ("UserProfileForm", UserProfileForm),
    ("CustomerCreateForm", CustomerCreateForm),
    ("PartyForm", PartyForm),
    ("CheckoutForm", CheckoutForm),
    ("VendorProductCreateForm", VendorProductCreateForm),
    ("AutoSMSToggleForm", AutoSMSToggleForm),
    ("FestivalCampaignForm", FestivalCampaignForm),
    ("SupplierPriceUploadForm", SupplierPriceUploadForm)
]

print("=== EXACT FORM CLASS & FIELD RECONCILIATION ===")
total_fields = 0
reconciliation = []

for name, cls in forms_list:
    inst = cls()
    field_names = list(inst.fields.keys())
    count = len(field_names)
    total_fields += count
    print(f"{name}: {count} fields -> {field_names}")
    reconciliation.append({
        "form_name": name,
        "module": cls.__module__,
        "field_count": count,
        "fields": field_names
    })

print(f"\nTOTAL FORMS: {len(forms_list)}")
print(f"TOTAL FIELDS ACROSS ALL 11 FORMS: {total_fields}")

with open(os.path.join(BASE_DIR, "scripts", "form_field_reconciliation.json"), "w", encoding="utf-8") as f:
    json.dump(reconciliation, f, indent=2)

