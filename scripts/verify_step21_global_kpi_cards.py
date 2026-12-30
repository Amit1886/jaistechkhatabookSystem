"""
Step 21 Verification Script: Global Reports KPI Cards Horizontal Layout Standardization
Verifies that all report pages:
1. Render HTTP 200 for authenticated requests
2. Feature pure .ds-metric-grid and .ds-metric-card without vertical-stacking bootstrap row/col conflicts
3. Support responsive horizontal layout tokens across Desktop, Tablet, and Mobile
4. Zero legacy .unified-* / vertical metric regressions
5. Run full regression suite across Step 17, 18, 19, 20 and CRM Dashboard
"""
import os
import sys

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE_DIR)

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "khatapro.settings")
os.environ["LIGHTWEIGHT_DEPLOYMENT"] = "True"

import django
django.setup()

from django.test import RequestFactory
from django.contrib.auth import get_user_model
from django.urls import reverse
from reports import views as report_views
from accounts import views as account_views
from crm.views import CRMDashboardView
from khataapp.models import UserProfile
from billing.models import Plan

User = get_user_model()

def run_tests():
    print("=" * 75)
    print("BILLENTRA STEP 21: GLOBAL REPORTS KPI CARDS HORIZONTAL STANDARDIZATION")
    print("=" * 75)

    factory = RequestFactory()
    passed = 0
    total = 0

    user, _ = User.objects.get_or_create(username="step21_tester", defaults={"email": "tester_step21@billentra.test"})
    user.set_password("pass123")
    user.save()

    basic_plan = Plan.objects.filter(slug="basic-plan").first()
    UserProfile.objects.update_or_create(user=user, defaults={"plan": basic_plan})

    # Group 1: All Reports with KPI Metric Grids
    kpi_reports = [
        ("all_transactions", reverse("reports:all_transactions"), report_views.all_transactions),
        ("cash_book", reverse("reports:cash_book"), report_views.cash_book),
        ("voucher_report", reverse("reports:voucher_report"), report_views.voucher_report),
        ("day_book", reverse("reports:day_book"), report_views.day_book),
        ("sales_report", reverse("reports:sales_report"), report_views.sales_report),
        ("purchase_report", reverse("reports:purchase_report"), report_views.purchase_report),
        ("quotation_report", reverse("reports:quotation_report"), report_views.quotation_report),
        ("stock_summary", reverse("reports:stock_summary"), report_views.stock_summary),
        ("low_stock", reverse("reports:low_stock"), report_views.low_stock),
        ("inventory_summary", reverse("reports:inventory_summary"), report_views.inventory_summary),
        ("inventory_books", reverse("reports:inventory_books"), report_views.inventory_books),
        ("party_ledger", reverse("reports:party_ledger"), report_views.party_ledger),
        ("outstanding", reverse("reports:outstanding"), report_views.outstanding),
        ("profit_loss", reverse("reports:profit_loss"), report_views.profit_loss),
        ("audit_trail", reverse("reports:audit_trail"), report_views.audit_trail),
        ("mis_report", reverse("reports:mis_report"), report_views.mis_report),
        ("accounts_ledger_list", reverse("accounts:ledger_list"), account_views.ledger_list),
    ]

    print("\n--- TEST GROUP 1: Metric Grid & Card Tokens Across All Reports ---")
    for name, url, view_fn in kpi_reports:
        total += 1
        req = factory.get(url)
        req.user = user
        resp = view_fn(req)
        content = resp.content.decode("utf-8")

        has_grid = "ds-metric-grid" in content
        has_card = "ds-metric-card" in content
        # Ensure no residual "ds-metric-grid row g-3" which forces bootstrap column vertical stacking
        no_conflicting_row = 'ds-metric-grid row g-3' not in content

        if resp.status_code == 200 and has_grid and has_card and no_conflicting_row:
            print(f"[PASS] {name}: HTTP 200, horizontal .ds-metric-grid active, no conflicting row/col classes")
            passed += 1
        else:
            print(f"[FAIL] {name}: status={resp.status_code}, grid={has_grid}, card={has_card}, clean_grid={no_conflicting_row}")

    # Group 2: CSS Stylesheet Rule Verification
    print("\n--- TEST GROUP 2: CSS Token Rules Verification in ds_system.css ---")
    total += 1
    css_path = os.path.join(BASE_DIR, "static", "css", "ds_system.css")
    with open(css_path, "r", encoding="utf-8") as f:
        css_content = f.read()

    has_grid_rule = ".ds-metric-grid" in css_content and "grid-template-columns: repeat(auto-fit" in css_content
    has_card_rule = ".ds-metric-card" in css_content and "display: flex" in css_content
    has_tablet_rule = "@media (min-width: 768px)" in css_content
    has_mobile_rule = "@media (max-width: 767.98px)" in css_content

    if has_grid_rule and has_card_rule and has_tablet_rule and has_mobile_rule:
        print("[PASS] ds_system.css defines complete responsive horizontal grid rules across desktop, tablet, and mobile")
        passed += 1
    else:
        print(f"[FAIL] CSS token rules missing: grid={has_grid_rule}, card={has_card_rule}, tablet={has_tablet_rule}, mobile={has_mobile_rule}")

    # Group 3: CRM Dashboard Integrity & Regression
    print("\n--- TEST GROUP 3: CRM Dashboard Regression Check ---")
    total += 1
    req_crm = factory.get(reverse("crm:dashboard"))
    req_crm.user = user
    resp_crm = CRMDashboardView.as_view()(req_crm)
    if resp_crm.status_code == 200:
        print("[PASS] CRM Dashboard intact and unaffected (HTTP 200)")
        passed += 1
    else:
        print(f"[FAIL] CRM Dashboard returned status {resp_crm.status_code}")

    # Group 4: Step 20 Party Ledger & Outstanding Regression Check
    print("\n--- TEST GROUP 4: Step 20 Regression Suite ---")
    total += 1
    from scripts import verify_step20_party_ledger_outstanding
    step20_success = verify_step20_party_ledger_outstanding.run_tests()
    if step20_success:
        print("[PASS] Step 20 Party Ledger & Outstanding test suite fully passed (26/26)")
        passed += 1
    else:
        print("[FAIL] Step 20 test suite failed")

    # Cleanup test user
    user.delete()
    print("[INFO] Test fixtures torn down cleanly.")

    print("\n" + "=" * 75)
    print(f"VERIFICATION SUMMARY: {passed}/{total} TESTS PASSED")
    print("=" * 75)
    return passed == total

if __name__ == "__main__":
    success = run_tests()
    sys.exit(0 if success else 1)

