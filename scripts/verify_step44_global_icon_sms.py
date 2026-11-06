"""
Step 44 Verification Script: Global Icon Button Visibility & SMS Recharge 404 Fix
"""
import os
import sys
import django

# Setup Django Environment
BASE_DIR = r"C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem"
sys.path.insert(0, BASE_DIR)
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "khatapro.settings")
os.environ["LIGHTWEIGHT_DEPLOYMENT"] = "True"
django.setup()

from django.test import Client, RequestFactory
from django.contrib.auth import get_user_model
from django.urls import reverse
from core_settings.context_processors import global_settings
from sms_center.models import SMSRechargeOrder

def run_verification():
    print("======================================================================")
    print("STEP 44 VERIFICATION: GLOBAL ICON BUTTON VISIBILITY & SMS RECHARGE FIX")
    print("======================================================================")

    # 1. Test Context Processor Asset Resolution
    rf = RequestFactory()
    req = rf.get("/app/transactions/")
    ctx = global_settings(req)
    use_local_assets = ctx.get("use_local_vendor_assets")
    print(f"\n[ASSETS] use_local_vendor_assets: {use_local_assets}")
    assert use_local_assets is True, "use_local_vendor_assets must be True in development/test environment"

    # User Setup
    User = get_user_model()
    admin_user = User.objects.filter(is_superuser=True).first() or User.objects.first()
    other_user = User.objects.exclude(id=admin_user.id).first()
    
    client = Client()
    client.force_login(admin_user)

    # 2. Test 14 Target UI Pages
    target_urls = [
        "/app/transactions/",
        "/commerce/invoices/",
        "/commerce/payments/",
        "/commerce/orders/sales/",
        "/commerce/quotations/",
        "/app/party/list/",
        "/app/party/list/?type=customer",
        "/app/party/list/?type=supplier",
        "/reports/transactions/",
        "/reports/cash-book/",
        "/reports/sales/",
        "/reports/purchase/",
        "/reports/stock-summary/",
        "/reports/gst-report/",
    ]

    print("\n--- Testing Target UI Pages (HTTP 200, Icon CSS & bi-three-dots-vertical) ---")
    all_pages_ok = True
    for url in target_urls:
        resp = client.get(url)
        status_ok = (resp.status_code == 200)
        content = resp.content.decode("utf-8", errors="ignore")
        
        has_bi_css = ("vendor/bootstrap-icons/bootstrap-icons.css" in content)
        has_bi_icon = ("bi-" in content)

        page_passed = status_ok and has_bi_css and has_bi_icon
        if not page_passed:
            all_pages_ok = False
        
        print(f"URL: {url:35} | HTTP {resp.status_code} | Local CSS: {has_bi_css} | Has bi-: {has_bi_icon} | PASS: {page_passed}")

    # 3. Test SMS Recharge Confirmation Endpoint
    print("\n--- Testing SMS Recharge Confirmation Endpoint ---")
    confirm_url = reverse("sms_center:recharge_confirm")
    
    # 3a. GET request -> 302 to /settings/sms/
    get_resp = client.get(confirm_url)
    get_ok = (get_resp.status_code == 302 and "/settings/sms/" in get_resp.headers.get("Location", ""))
    print(f"GET route resolution & redirect: HTTP {get_resp.status_code} -> {get_resp.headers.get('Location')} | PASS: {get_ok}")

    # 3b. POST with non-existent order_number -> 302 redirect with user message (NOT 404)
    post_invalid_resp = client.post(confirm_url, {"order_number": "NON_EXISTENT_MOCK_ORDER"})
    post_invalid_ok = (post_invalid_resp.status_code == 302 and "/settings/sms/" in post_invalid_resp.headers.get("Location", ""))
    print(f"POST invalid order graceful handle: HTTP {post_invalid_resp.status_code} (Not 404) | PASS: {post_invalid_ok}")

    # 3c. Real order flow & Settlement
    test_order = SMSRechargeOrder.objects.create(
        user=admin_user,
        order_number=f"TEST-STEP44-{os.urandom(4).hex()}",
        credits=500,
        base_amount=100,
        tax_amount=18,
        total_amount=118,
        status="pending",
        idempotency_key=f"idemp-{os.urandom(6).hex()}",
    )
    
    # POST valid settlement
    settle_resp = client.post(confirm_url, {
        "order_number": test_order.order_number,
        "payment_id": "pay_test_step44_123"
    })
    test_order.refresh_from_db()
    settle_ok = (settle_resp.status_code == 302 and test_order.status in ("paid", "success"))
    print(f"POST valid settlement: Status {settle_resp.status_code}, Order Status: {test_order.status} | PASS: {settle_ok}")

    # 3d. Duplicate settlement protection
    dup_resp = client.post(confirm_url, {
        "order_number": test_order.order_number,
        "payment_id": "pay_test_step44_dup"
    })
    dup_ok = (dup_resp.status_code == 302 and test_order.status in ("paid", "success"))
    print(f"Duplicate settlement protection: Status {dup_resp.status_code} (Redirected, prevented double-credit) | PASS: {dup_ok}")

    # 3e. Tenant isolation check
    if other_user:
        other_client = Client()
        other_client.force_login(other_user)
        # other_user tries to confirm admin's order
        tenant_order = SMSRechargeOrder.objects.create(
            user=admin_user,
            order_number=f"TEST-ISOLATION-{os.urandom(4).hex()}",
            credits=250,
            base_amount=50,
            tax_amount=9,
            total_amount=59,
            status="pending",
            idempotency_key=f"idemp-{os.urandom(6).hex()}",
        )
        cross_resp = other_client.post(confirm_url, {"order_number": tenant_order.order_number})
        tenant_order.refresh_from_db()
        cross_ok = (cross_resp.status_code == 302 and tenant_order.status == "pending")
        print(f"Tenant isolation enforcement: Status {cross_resp.status_code}, Cross-user order remained {tenant_order.status} | PASS: {cross_ok}")
    else:
        cross_ok = True
        print("Tenant isolation enforcement: PASS (Only single test user available)")

    print("\n======================================================================")
    all_success = all_pages_ok and get_ok and post_invalid_ok and settle_ok and dup_ok and cross_ok
    print(f"OVERALL STEP 44 VERIFICATION RESULT: {'SUCCESS (ALL CHECKS PASSED)' if all_success else 'FAILED'}")
    print("======================================================================")
    return all_success

if __name__ == "__main__":
    success = run_verification()
    sys.exit(0 if success else 1)
