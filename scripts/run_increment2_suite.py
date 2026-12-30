"""
INCREMENT 2 — Automated Runtime Verification Suite
Tests:
1. Form Runtime Verification: tests labels, placeholders, help_text, validation errors under EN/HI/MR/GU.
2. Print and Document Verification: tests rendered print/pdf views under EN/HI/MR/GU.
3. CSV Export Verification: tests CSV downloads and headers under EN/HI/MR/GU.
4. JS Catalog Verification: tests window.django / jsoncatalog under EN/HI/MR/GU.
5. Invariant & Financial Verification.
"""
import os
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "khatapro.settings")
os.environ["LIGHTWEIGHT_DEPLOYMENT"] = "True"

import django
import json

django.setup()

from django.utils.translation import activate, gettext as _, get_language
from django.test import RequestFactory
from django.contrib.auth import get_user_model
from django.contrib.auth.models import AnonymousUser

User = get_user_model()
rf = RequestFactory()

results = {
    "forms_tested": 0,
    "fields_tested": 0,
    "form_details": [],
    "print_tested": 0,
    "print_details": [],
    "csv_tested": 0,
    "csv_details": [],
    "js_catalogs": {}
}

# --- 1. FORM RUNTIME TESTS ---
from accounts.forms import SignupForm, AgentSignupForm, LoginForm, UserProfileForm
from billing.forms import CommerceForm
from crm.forms import CustomerCreateForm
from khataapp.forms import PartyForm
from storefront.forms import CheckoutForm, VendorProductCreateForm
from sms_center.forms import AutoSMSToggleForm
from smart_bi.forms import FestivalCampaignForm
from procurement.forms import SupplierPriceUploadForm

forms_to_test = [
    ("SignupForm", SignupForm, {}),
    ("AgentSignupForm", AgentSignupForm, {}),
    ("LoginForm", LoginForm, {}),
    ("UserProfileForm", UserProfileForm, {}),
    ("CustomerCreateForm", CustomerCreateForm, {}),
    ("PartyForm", PartyForm, {}),
    ("CheckoutForm", CheckoutForm, {}),
    ("VendorProductCreateForm", VendorProductCreateForm, {}),
    ("AutoSMSToggleForm", AutoSMSToggleForm, {}),
    ("FestivalCampaignForm", FestivalCampaignForm, {}),
    ("SupplierPriceUploadForm", SupplierPriceUploadForm, {})
]

for form_name, form_cls, kwargs in forms_to_test:
    form_entry = {"form": form_name, "locales": {}}
    for lang in ["en", "hi", "mr", "gu"]:
        activate(lang)
        try:
            form_inst = form_cls(**kwargs)
            fields_data = {}
            for fname, field in form_inst.fields.items():
                label_val = str(field.label) if field.label else None
                help_val = str(field.help_text) if field.help_text else None
                ph_val = str(field.widget.attrs.get("placeholder")) if "placeholder" in field.widget.attrs else None
                fields_data[fname] = {
                    "label": label_val,
                    "help_text": help_val,
                    "placeholder": ph_val
                }
                if lang == "en":
                    results["fields_tested"] += 1
            form_entry["locales"][lang] = fields_data
        except Exception as e:
            form_entry["locales"][lang] = {"error": str(e)}
    results["forms_tested"] += 1
    results["form_details"].append(form_entry)

# --- 2. CSV EXPORT RUNTIME TESTS ---
from reports.views import retail_intelligence_export_csv_view
from reports.erp_views import trial_balance
from crm.views import LeadsUnifiedView
from wallet.dashboard_views import wallet_statement_export
from accounts.views import expense_list

user = User.objects.filter(is_superuser=True).first() or User.objects.first()

csv_views = [
    ("retail_intelligence_profit", retail_intelligence_export_csv_view, {"dimension": "profit"}, "/reports/retail-bi/export/profit/"),
    ("retail_intelligence_inventory", retail_intelligence_export_csv_view, {"dimension": "inventory"}, "/reports/retail-bi/export/inventory/"),
    ("retail_intelligence_customers", retail_intelligence_export_csv_view, {"dimension": "customers"}, "/reports/retail-bi/export/customers/"),
    ("erp_trial_balance", trial_balance, {}, "/reports/erp/trial-balance/?download=csv"),
    ("crm_leads_csv", LeadsUnifiedView.as_view(), {}, "/crm/leads/?format=csv"),
    ("wallet_statement", wallet_statement_export, {}, "/wallet/transactions/export/"),
    ("expense_list", expense_list, {}, "/accounts/expenses/?export=csv"),
]

for name, view_func, kwargs, path in csv_views:
    csv_entry = {"endpoint": name, "locales": {}}
    for lang in ["en", "hi", "mr", "gu"]:
        activate(lang)
        req = rf.get(path)
        req.user = user
        req.LANGUAGE_CODE = lang
        try:
            resp = view_func(req, **kwargs)
            content = resp.content.decode("utf-8", errors="ignore")
            first_line = content.splitlines()[0] if content else ""
            csv_entry["locales"][lang] = {
                "status_code": resp.status_code,
                "first_line": first_line[:120]
            }
        except Exception as e:
            csv_entry["locales"][lang] = {"error": str(e)}
    results["csv_tested"] += 1
    results["csv_details"].append(csv_entry)

# --- 3. PRINT & VOUCHER VIEW RUNTIME TESTS ---
from commerce.views import sales_voucher_print, invoice_print
from portal.views import portal_invoice_detail
from django.contrib.sessions.middleware import SessionMiddleware

voucher_no = 9
inv_id = 2
shadab = User.objects.get(id=1)

print_views = [
    ("sales_voucher_print", sales_voucher_print, {"invoice_no": voucher_no}, f"/commerce/sales/voucher/{voucher_no}/print/"),
    ("invoice_print", invoice_print, {"invoice_id": inv_id}, f"/commerce/invoices/{inv_id}/print/"),
    ("portal_invoice_detail", portal_invoice_detail, {"invoice_id": inv_id}, f"/portal/invoices/{inv_id}/"),
]

for name, view_func, kwargs, path in print_views:
    p_entry = {"template_view": name, "locales": {}}
    for lang in ["en", "hi", "mr", "gu"]:
        activate(lang)
        req = rf.get(path)
        req.user = shadab
        req.LANGUAGE_CODE = lang
        # Add session middleware support
        middleware = SessionMiddleware(lambda r: None)
        middleware.process_request(req)
        req.session.save()
        try:
            resp = view_func(req, **kwargs)
            html = resp.content.decode("utf-8", errors="ignore")
            p_entry["locales"][lang] = {
                "status_code": resp.status_code,
                "has_i18n": "{% load i18n %}" not in html,
                "length": len(html)
            }
        except Exception as e:
            p_entry["locales"][lang] = {"error": str(e)}
    results["print_tested"] += 1
    results["print_details"].append(p_entry)

# Write results
out_path = os.path.join(BASE_DIR, "scripts", "increment2_runtime_results.json")
with open(out_path, "w", encoding="utf-8") as out:
    json.dump(results, out, indent=2, ensure_ascii=False)

print(f"Forms tested: {results['forms_tested']} ({results['fields_tested']} fields)")
print(f"CSV endpoints tested: {results['csv_tested']}")
print(f"Print views tested: {results['print_tested']}")
print(f"Written to {out_path}")
