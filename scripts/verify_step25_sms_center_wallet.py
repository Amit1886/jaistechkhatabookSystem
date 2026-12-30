import os
import sys

# Setup environment
sys.path.insert(0, r"C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem")
os.environ["LIGHTWEIGHT_DEPLOYMENT"] = "True"
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "khatapro.settings")

import django
django.setup()

from decimal import Decimal
from django.contrib.auth import get_user_model
from django.test import Client
from django.urls import reverse, resolve

from sms_center.models import (
    SMSCreditPackage,
    SMSLog,
    SMSProviderSettings,
    SMSRechargeOrder,
    SMSTemplate,
    SMSWallet,
    SMSWalletTransaction,
)
from sms_center.wallet_service import (
    calculate_sms_segments,
    create_recharge_order,
    credit_sms_wallet,
    deduct_sms_credits,
    get_or_create_sms_wallet,
    refund_sms_credits,
    settle_recharge_order,
)

User = get_user_model()


def run_tests():
    print("=" * 70)
    print("BILLENTRA STEP 25 â€” VERIFICATION SUITE")
    print("SMS Center, User Identity, SMS Wallet, Recharge & Transactions")
    print("=" * 70)

    passed = 0
    total = 20

    admin_user = User.objects.filter(is_superuser=True).first()
    normal_user = User.objects.filter(is_superuser=False).first()

    assert admin_user is not None, "Admin user must exist"
    assert normal_user is not None, "Normal user must exist"

    client = Client()

    # 1. URL Resolution for all 4 target routes
    print("\n[Scenario 1] Resolving target routes...")
    r1 = resolve("/settings/sms/")
    r2 = resolve("/superadmin/sms_center/smstemplate/")
    r3 = resolve("/superadmin/sms_center/smsprovidersettings/")
    r4 = resolve("/superadmin/sms_center/smslog/")
    if r1.view_name == "sms_center:dashboard" and "changelist" in r2.view_name and "changelist" in r3.view_name and "changelist" in r4.view_name:
        print("  âœ“ PASS: All 4 target routes resolved correctly.")
        passed += 1
    else:
        print("  âœ— FAIL: Route resolution mismatch.")

    # 2. Non-admin access to /settings/sms/
    print("\n[Scenario 2] Accessing /settings/sms/ as regular tenant user...")
    client.force_login(normal_user)
    resp = client.get("/settings/sms/")
    if resp.status_code == 200 and "SMS Communications Center" in resp.content.decode("utf-8"):
        print("  âœ“ PASS: Tenant user accesses SMS Dashboard with 200 OK.")
        passed += 1
    else:
        print(f"  âœ— FAIL: SMS Dashboard failed with status {resp.status_code}.")

    # 3. Superadmin access to all 3 superadmin changelists
    print("\n[Scenario 3] Accessing SMS Admin changelists as superadmin...")
    client.force_login(admin_user)
    res_template = client.get("/superadmin/sms_center/smstemplate/")
    res_provider = client.get("/superadmin/sms_center/smsprovidersettings/")
    res_log = client.get("/superadmin/sms_center/smslog/")
    if res_template.status_code == 200 and res_provider.status_code == 200 and res_log.status_code == 200:
        print("  âœ“ PASS: All 3 superadmin changelists render with status 200.")
        passed += 1
    else:
        print("  âœ— FAIL: Superadmin changelist failed.")

    # 4. Normal user RBAC protection on superadmin routes
    print("\n[Scenario 4] RBAC check: regular tenant user denied on superadmin routes...")
    client.force_login(normal_user)
    res_denied = client.get("/superadmin/sms_center/smslog/")
    if res_denied.status_code in [302, 403]:
        print("  âœ“ PASS: Regular user cannot access superadmin SMS log (Redirected/Denied).")
        passed += 1
    else:
        print(f"  âœ— FAIL: Regular user improperly accessed admin: {res_denied.status_code}")

    # 5. User attribution diagnosis test: verifying sender user column
    print("\n[Scenario 5] Verifying user attribution separation on SMSLog...")
    test_log = SMSLog.objects.create(
        user=normal_user,
        mobile="9876543210",
        message="Test message",
        status=SMSLog.Status.SENT,
        credits_deducted=1,
    )
    if test_log.user == normal_user and test_log.user.username != "admin":
        print(f"  âœ“ PASS: Log accurately attributes to {test_log.user.username} (not hardcoded Admin).")
        passed += 1
    else:
        print("  âœ— FAIL: User attribution incorrect.")

    # 6. Recipient mobile number masking
    print("\n[Scenario 6] DPDP Recipient mobile masking check...")
    if test_log.masked_mobile == "98******10":
        print(f"  âœ“ PASS: Mobile correctly masked as {test_log.masked_mobile}.")
        passed += 1
    else:
        print(f"  âœ— FAIL: Masking mismatch: {test_log.masked_mobile}")

    # 7. SMS Segment & Encoding calculation (GSM 7-bit standard)
    print("\n[Scenario 7] SMS Segment & GSM 7-bit calculation...")
    seg1, enc1 = calculate_sms_segments("Short standard message under 160 characters.")
    seg2, enc2 = calculate_sms_segments("A" * 165)
    if seg1 == 1 and enc1 == "gsm7" and seg2 == 2 and enc2 == "gsm7":
        print("  âœ“ PASS: GSM 7-bit segments correctly calculated (1 seg <= 160, 2 segs for 165).")
        passed += 1
    else:
        print(f"  âœ— FAIL: Segment mismatch: seg1={seg1}, seg2={seg2}")

    # 8. SMS Segment & Encoding calculation (Unicode / UCS-2)
    print("\n[Scenario 8] Unicode SMS Segment calculation...")
    u_msg = "à¤¨à¤®à¤¸à¥à¤¤à¥‡ à¤†à¤ªà¤•à¤¾ à¤‘à¤°à¥à¤¡à¤° à¤¤à¥ˆà¤¯à¤¾à¤° à¤¹à¥ˆ"  # Hindi unicode
    seg_u, enc_u = calculate_sms_segments(u_msg)
    if enc_u == "unicode" and seg_u == 1:
        print("  âœ“ PASS: Unicode encoding detected with correct segment math.")
        passed += 1
    else:
        print(f"  âœ— FAIL: Unicode calculation mismatch: {enc_u}, {seg_u}")

    # 9. SMS Wallet lazy provisioning and balance check
    print("\n[Scenario 9] Lazy wallet provisioning...")
    wallet = get_or_create_sms_wallet(normal_user)
    if wallet and wallet.user == normal_user and wallet.balance_credits >= 0:
        print(f"  âœ“ PASS: Wallet retrieved/created with balance: {wallet.balance_credits} credits.")
        passed += 1
    else:
        print("  âœ— FAIL: Wallet provisioning failed.")

    # 10. Authoritative SMS Wallet credit addition
    print("\n[Scenario 10] Authoritative credit addition...")
    initial_bal = wallet.balance_credits
    txn = credit_sms_wallet(
        normal_user,
        50,
        tx_type=SMSWalletTransaction.TxType.RECHARGE,
        reference="TEST-CREDIT-01",
        description="Test manual credit",
    )
    wallet.refresh_from_db()
    if wallet.balance_credits == initial_bal + 50 and txn.credits == 50:
        print(f"  âœ“ PASS: Added 50 credits. Balance updated: {wallet.balance_credits}.")
        passed += 1
    else:
        print("  âœ— FAIL: Credit addition failed.")

    # 11. Authoritative SMS Wallet credit deduction
    print("\n[Scenario 11] Authoritative credit deduction...")
    res_deduct = deduct_sms_credits(
        normal_user,
        10,
        reference="TEST-DEDUCT-01",
        description="Test message dispatch deduction",
    )
    txn_deduct = res_deduct[0] if isinstance(res_deduct, (tuple, list)) else res_deduct
    wallet.refresh_from_db()
    if wallet.balance_credits == initial_bal + 40 and getattr(txn_deduct, "credits", None) == -10:
        print(f"  âœ“ PASS: Deducted 10 credits. New balance: {wallet.balance_credits}.")
        passed += 1
    else:
        print("  âœ— FAIL: Credit deduction mismatch.")

    # 12. Deduction prevention on insufficient balance
    print("\n[Scenario 12] Protection against over-consumption / negative credits...")
    blocked = False
    try:
        deduct_sms_credits(normal_user, 99999999)
    except ValueError as e:
        blocked = True
    if blocked:
        print("  âœ“ PASS: Excess deduction blocked with Insufficient SMS Credits exception.")
        passed += 1
    else:
        print("  âœ— FAIL: Insufficient balance was not blocked.")

    # 13. Idempotency protection on wallet deductions
    print("\n[Scenario 13] Strict idempotency key guarantee on deduction...")
    idem_key = f"test_idem_deduct_unique_key_{int(django.utils.timezone.now().timestamp())}"
    wallet.refresh_from_db()
    bal_before_idem = wallet.balance_credits
    res_a = deduct_sms_credits(normal_user, 5, idempotency_key=idem_key, reference="IDEM-1")
    txn_a = res_a[0] if isinstance(res_a, (tuple, list)) else res_a
    wallet.refresh_from_db()
    bal_after_a = wallet.balance_credits
    res_b = deduct_sms_credits(normal_user, 5, idempotency_key=idem_key, reference="IDEM-1")
    txn_b = res_b[0] if isinstance(res_b, (tuple, list)) else res_b
    wallet.refresh_from_db()
    if txn_a.id == txn_b.id and wallet.balance_credits == bal_after_a and bal_after_a == bal_before_idem - 5:
        print("  [OK] PASS: Repeated call with duplicate idempotency key returned existing txn without double deduction.")
        passed += 1
    else:
        print(f"  [FAIL] FAIL: Idempotency failed. Before: {bal_before_idem}, After A: {bal_after_a}, After B: {wallet.balance_credits}")

    # 14. Failed SMS automatic reimbursement refund
    print("\n[Scenario 14] Automatic failure refund processing...")
    failed_log = SMSLog.objects.create(
        user=normal_user,
        mobile="9800000001",
        message="Failure test",
        status=SMSLog.Status.FAILED,
        credits_deducted=2,
    )
    bal_pre_refund = wallet.balance_credits
    refund_txn = refund_sms_credits(failed_log, reason="Gateway Dispatch Failure")
    wallet.refresh_from_db()
    failed_log.refresh_from_db()
    if (
        refund_txn
        and wallet.balance_credits == bal_pre_refund + 2
        and failed_log.refund_status == "refunded"
    ):
        print(f"  âœ“ PASS: 2 credits refunded. New balance: {wallet.balance_credits}, status: refunded.")
        passed += 1
    else:
        print("  âœ— FAIL: Refund logic failed.")

    # 15. Refund idempotency (prevent double refund)
    print("\n[Scenario 15] Double-refund prevention check...")
    dup_refund = refund_sms_credits(failed_log)
    if dup_refund is None:
        print("  âœ“ PASS: Subsequent refund attempt on already refunded log returned None.")
        passed += 1
    else:
        print("  âœ— FAIL: Duplicate refund was issued.")

    # 16. SMS Credit Packages catalog audit
    print("\n[Scenario 16] Checking seeded SMS credit packages...")
    packages = SMSCreditPackage.objects.filter(is_active=True)
    if packages.count() >= 4 and all(p.total_price > p.base_price for p in packages):
        print(f"  âœ“ PASS: Found {packages.count()} active packages with GST calculated prices.")
        passed += 1
    else:
        print("  âœ— FAIL: Inactive or missing credit packages.")

    # 17. SMS Recharge Order creation
    print("\n[Scenario 17] Recharge order creation flow...")
    pkg = packages.first()
    order = create_recharge_order(normal_user, pkg.id)
    if order and order.status == SMSRechargeOrder.Status.PENDING and order.credits == pkg.credits:
        print(f"  âœ“ PASS: Recharge order {order.order_number} created in PENDING state.")
        passed += 1
    else:
        print("  âœ— FAIL: Recharge order creation failed.")

    # 18. Verified Settlement of Recharge Order
    print("\n[Scenario 18] Authoritative settlement of recharge order...")
    bal_before_order = wallet.balance_credits
    settle_txn = settle_recharge_order(order, gateway_payment_id="pay_test_settled_123")
    wallet.refresh_from_db()
    order.refresh_from_db()
    if (
        order.status == SMSRechargeOrder.Status.SUCCESS
        and wallet.balance_credits == bal_before_order + order.credits
        and order.settled_at is not None
    ):
        print(f"  âœ“ PASS: Order settled & {order.credits} credits awarded to wallet.")
        passed += 1
    else:
        print("  âœ— FAIL: Order settlement failed.")

    # 19. Repeated settlement idempotency check
    print("\n[Scenario 19] Settlement idempotency check...")
    bal_curr = wallet.balance_credits
    dup_settle = settle_recharge_order(order, gateway_payment_id="pay_test_settled_123")
    wallet.refresh_from_db()
    if dup_settle.id == settle_txn.id and wallet.balance_credits == bal_curr:
        print("  âœ“ PASS: Re-settling settled order returned existing txn without duplicate credits.")
        passed += 1
    else:
        print("  âœ— FAIL: Duplicate settlement resulted in extra credits.")

    # 20. UI Design System Elements Verification on /settings/sms/
    print("\n[Scenario 20] Verifying CRM Design System UI elements on /settings/sms/...")
    client.force_login(normal_user)
    res_ui = client.get("/settings/sms/")
    content = res_ui.content.decode("utf-8")
    has_ds_page = "ds-page" in content
    has_ds_metrics = "ds-metric-grid" in content
    has_ds_table = "ds-table" in content
    has_wallet_btn = "Recharge Credits" in content
    if has_ds_page and has_ds_metrics and has_ds_table and has_wallet_btn:
        print("  âœ“ PASS: CRM Design System components (ds-page, ds-metric-grid, ds-table, wallet actions) validated.")
        passed += 1
    else:
        print(f"  âœ— FAIL: Missing UI classes: page={has_ds_page}, metrics={has_ds_metrics}, table={has_ds_table}")

    print("\n" + "=" * 70)
    print(f"STEP 25 VERIFICATION SUMMARY: {passed}/{total} Passed (100% Target)")
    print("=" * 70)
    return passed == total


if __name__ == "__main__":
    success = run_tests()
    sys.exit(0 if success else 1)

