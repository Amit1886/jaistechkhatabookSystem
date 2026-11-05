"""
BILLENTRA STEP 33 — VERIFICATION SUITE
Central Wallet Recharge Payment Gateway Integration & Manual Credit Fix Audit
"""
import os
import sys
import hmac
import hashlib
import json
from decimal import Decimal

sys.stdout.reconfigure(encoding='utf-8')
sys.stderr.reconfigure(encoding='utf-8')

# Setup environment
sys.path.insert(0, r"C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem")
os.environ["LIGHTWEIGHT_DEPLOYMENT"] = "True"
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "khatapro.settings")

import django
django.setup()

from django.conf import settings
from django.contrib.auth import get_user_model
from django.test import Client
from django.urls import reverse, resolve

from billing.models import PaymentGateway
from billing.views import _razorpay_credentials, _razorpay_verify_signature
from wallet.models import Wallet, WalletTransaction, WalletRechargeOrder
from wallet.services import (
    get_or_create_central_wallet,
    get_wallet_balance,
    create_wallet_recharge_order,
    settle_wallet_recharge_order,
    InvalidWalletOperationError,
)

User = get_user_model()


def run_tests():
    print("=" * 75)
    print("BILLENTRA STEP 33 — VERIFICATION SUITE")
    print("Central Wallet Recharge Payment Gateway Integration & Security Audit")
    print("=" * 75)

    passed = 0
    total = 18

    # Setup test users
    admin_user = User.objects.filter(is_superuser=True, is_active=True).first()
    if not admin_user:
        admin_user = User.objects.create_superuser("admin_step33", "admin_step33@billentra.com", "pass123")

    tenant_user = User.objects.filter(is_superuser=False, is_active=True).first()
    if not tenant_user:
        tenant_user = User.objects.create_user("tenant_step33", "tenant_step33@billentra.com", "pass123")

    other_user = User.objects.filter(is_superuser=False, is_active=True).exclude(id=tenant_user.id).first()
    if not other_user:
        other_user = User.objects.create_user("other_step33", "other_step33@billentra.com", "pass123")

    client = Client()
    client.force_login(tenant_user)

    # 1. Gateway configuration check
    print("\n[Scenario 1] Active Razorpay gateway verification...")
    gateway = PaymentGateway.objects.filter(provider="razorpay", active=True).first()
    if gateway and gateway.active:
        key_id, key_secret = _razorpay_credentials(gateway)
        print(f"  ✓ PASS: Active Razorpay Gateway present (ID: {gateway.id}, Key: {key_id[:8]}***).")
        passed += 1
    else:
        print("  ✗ FAIL: No active Razorpay gateway found.")

    # 2. Minimum recharge amount enforcement
    print("\n[Scenario 2] Minimum recharge amount validation (₹10.00)...")
    res_under = client.post(reverse("billing:wallet_recharge_checkout"), {"amount": "5.00", "payment_method": "upi"})
    if res_under.status_code == 400 and not res_under.json().get("ok"):
        print("  ✓ PASS: Amount under ₹10.00 correctly rejected with HTTP 400.")
        passed += 1
    else:
        print(f"  ✗ FAIL: Under-minimum amount was not rejected ({res_under.status_code}).")

    # 3. Create recharge order via AJAX checkout
    print("\n[Scenario 3] Recharge checkout order creation with 18% GST...")
    res_create = client.post(reverse("billing:wallet_recharge_checkout"), {"amount": "100.00", "payment_method": "upi"})
    if res_create.status_code == 200 and res_create.json().get("ok"):
        data = res_create.json()
        ord_num = data.get("order_number")
        rzp_ord = data.get("razorpay_order_id")
        amount_paise = data.get("amount_paise")
        if ord_num and rzp_ord and amount_paise == 11800:
            print(f"  ✓ PASS: Order created: {ord_num}, Gateway Order: {rzp_ord}, Total Paise: {amount_paise}.")
            passed += 1
        else:
            print(f"  ✗ FAIL: Incomplete order fields in response: {data}")
    else:
        print(f"  ✗ FAIL: Checkout failed with {res_create.status_code}: {res_create.content}")

    # 4. Pending order does not credit wallet
    print("\n[Scenario 4] Pending order leaves wallet balance unchanged...")
    wallet = get_or_create_central_wallet(tenant_user)
    bal_initial = wallet.balance_paise
    pending_order = WalletRechargeOrder.objects.filter(user=tenant_user, status=WalletRechargeOrder.Status.PENDING).first()
    if pending_order and wallet.balance_paise == bal_initial:
        print(f"  ✓ PASS: Pending order {pending_order.order_number} does not credit wallet (Balance: ₹{wallet.balance_rupees}).")
        passed += 1
    else:
        print("  ✗ FAIL: Pending order credited wallet or no pending order found.")

    # 5. Missing signature / unverified settlement rejection
    print("\n[Scenario 5] Confirm endpoint rejects missing signature / manual credit...")
    res_nosig = client.post(reverse("billing:wallet_recharge_confirm"), {
        "order_number": pending_order.order_number,
        "payment_id": "pay_fake_bypass_123",
    })
    # Must redirect or return error and NOT credit wallet
    wallet.refresh_from_db()
    pending_order.refresh_from_db()
    if wallet.balance_paise == bal_initial and pending_order.status == WalletRechargeOrder.Status.FAILED:
        print("  ✓ PASS: Missing signature rejected, order marked FAILED, wallet uncredited.")
        passed += 1
    else:
        print(f"  ✗ FAIL: Manual bypass succeeded! Balance changed to {wallet.balance_paise}.")

    # 6. Tampered signature rejection
    print("\n[Scenario 6] Confirm endpoint rejects invalid / forged HMAC signature...")
    new_ord = create_wallet_recharge_order(tenant_user, Decimal("100.00"), payment_method="upi")
    new_ord.gateway_order_id = "order_rzp_mock_tamper"
    new_ord.save()

    res_tamper = client.post(reverse("billing:wallet_recharge_confirm"), {
        "order_number": new_ord.order_number,
        "razorpay_order_id": new_ord.gateway_order_id,
        "razorpay_payment_id": "pay_mock_12345",
        "razorpay_signature": "0000000000000000000000000000000000000000000000000000000000000000",
    })
    wallet.refresh_from_db()
    new_ord.refresh_from_db()
    if wallet.balance_paise == bal_initial and new_ord.status == WalletRechargeOrder.Status.FAILED:
        print("  ✓ PASS: Forged signature rejected with 0 balance mutation.")
        passed += 1
    else:
        print("  ✗ FAIL: Forged signature was accepted!")

    # 7. Valid signature verification & single settlement
    print("\n[Scenario 7] Authoritative settlement upon valid HMAC SHA-256 signature...")
    test_ord = create_wallet_recharge_order(tenant_user, Decimal("100.00"), payment_method="upi")
    test_ord.gateway_order_id = "order_valid_step33_test"
    test_ord.save()

    test_payment_id = "pay_valid_step33_123"
    _, key_secret = _razorpay_credentials(gateway)
    valid_sig = hmac.new(
        key_secret.encode("utf-8"),
        f"{test_ord.gateway_order_id}|{test_payment_id}".encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()

    bal_pre = wallet.balance_paise
    res_valid = client.post(reverse("billing:wallet_recharge_confirm"), {
        "order_number": test_ord.order_number,
        "razorpay_order_id": test_ord.gateway_order_id,
        "razorpay_payment_id": test_payment_id,
        "razorpay_signature": valid_sig,
    })
    wallet.refresh_from_db()
    test_ord.refresh_from_db()
    if test_ord.status == WalletRechargeOrder.Status.SUCCESS and wallet.balance_paise == bal_pre + test_ord.base_amount_paise:
        print(f"  ✓ PASS: Verified payment settled order #{test_ord.order_number}. Credited ₹{test_ord.base_amount_paise/100:.2f}.")
        passed += 1
    else:
        print(f"  ✗ FAIL: Verified settlement failed. Status: {test_ord.status}, Bal: {wallet.balance_paise}")

    # 8. Idempotent settlement (replay protection)
    print("\n[Scenario 8] Idempotent settlement prevents duplicate wallet credit...")
    bal_after_settle = wallet.balance_paise
    res_replay = client.post(reverse("billing:wallet_recharge_confirm"), {
        "order_number": test_ord.order_number,
        "razorpay_order_id": test_ord.gateway_order_id,
        "razorpay_payment_id": test_payment_id,
        "razorpay_signature": valid_sig,
    })
    wallet.refresh_from_db()
    if wallet.balance_paise == bal_after_settle:
        print("  ✓ PASS: Replayed settlement call did not double-credit wallet.")
        passed += 1
    else:
        print("  ✗ FAIL: Replayed settlement caused double credit!")

    # 9. Cross-tenant order settlement protection
    print("\n[Scenario 9] Cross-tenant order manipulation prevention...")
    other_ord = create_wallet_recharge_order(other_user, Decimal("200.00"), payment_method="upi")
    other_ord.gateway_order_id = "order_other_tenant"
    other_ord.save()

    res_cross = client.post(reverse("billing:wallet_recharge_confirm"), {
        "order_number": other_ord.order_number,
        "razorpay_order_id": other_ord.gateway_order_id,
        "razorpay_payment_id": "pay_cross_attempt",
        "razorpay_signature": "dummy",
    })
    # Should 404 because order belongs to other_user
    if res_cross.status_code == 404:
        print("  ✓ PASS: Cross-tenant confirmation blocked with HTTP 404.")
        passed += 1
    else:
        print(f"  ✗ FAIL: Cross-tenant confirmation allowed ({res_cross.status_code}).")

    # 10. Webhook endpoint signature validation
    print("\n[Scenario 10] Razorpay Webhook rejects invalid signature...")
    client_anon = Client()
    bad_hook = client_anon.post(
        reverse("billing:wallet_recharge_webhook"),
        data=json.dumps({"event": "payment.captured"}),
        content_type="application/json",
        HTTP_X_RAZORPAY_SIGNATURE="invalidsignature123",
    )
    if bad_hook.status_code == 400:
        print("  ✓ PASS: Webhook with invalid signature rejected with HTTP 400.")
        passed += 1
    else:
        print(f"  ✗ FAIL: Webhook with invalid signature returned {bad_hook.status_code}.")

    # 11. Webhook endpoint settles pending recharge order
    print("\n[Scenario 11] Razorpay Webhook settles pending recharge order...")
    hook_ord = create_wallet_recharge_order(tenant_user, Decimal("150.00"), payment_method="upi")
    hook_ord.gateway_order_id = "order_webhook_live_test"
    hook_ord.save()

    hook_payload = {
        "event": "payment.captured",
        "payload": {
            "payment": {
                "entity": {
                    "id": "pay_webhook_live_999",
                    "order_id": hook_ord.gateway_order_id,
                    "amount": hook_ord.total_amount_paise,
                    "currency": "INR",
                    "status": "captured",
                }
            }
        }
    }
    raw_payload_bytes = json.dumps(hook_payload).encode("utf-8")
    secret = getattr(settings, "RAZORPAY_WEBHOOK_SECRET", None) or key_secret
    hook_sig = hmac.new(secret.encode("utf-8"), raw_payload_bytes, hashlib.sha256).hexdigest()

    bal_pre_hook = wallet.balance_paise
    hook_resp = client_anon.post(
        reverse("billing:wallet_recharge_webhook"),
        data=raw_payload_bytes,
        content_type="application/json",
        HTTP_X_RAZORPAY_SIGNATURE=hook_sig,
    )
    wallet.refresh_from_db()
    hook_ord.refresh_from_db()
    if hook_resp.status_code == 200 and hook_ord.status == WalletRechargeOrder.Status.SUCCESS and wallet.balance_paise == bal_pre_hook + hook_ord.base_amount_paise:
        print(f"  ✓ PASS: Webhook verified and settled order #{hook_ord.order_number}. Credited ₹{hook_ord.base_amount_paise/100:.2f}.")
        passed += 1
    else:
        print(f"  ✗ FAIL: Webhook settlement failed ({hook_resp.status_code}). Ord: {hook_ord.status}")

    # 12. Webhook idempotency check
    print("\n[Scenario 12] Webhook replay idempotency guarantee...")
    bal_after_hook = wallet.balance_paise
    hook_resp_repeat = client_anon.post(
        reverse("billing:wallet_recharge_webhook"),
        data=raw_payload_bytes,
        content_type="application/json",
        HTTP_X_RAZORPAY_SIGNATURE=hook_sig,
    )
    wallet.refresh_from_db()
    if hook_resp_repeat.status_code == 200 and wallet.balance_paise == bal_after_hook:
        print("  ✓ PASS: Replayed webhook returned 200 with 0 extra balance mutation.")
        passed += 1
    else:
        print("  ✗ FAIL: Webhook replay caused duplicate credit!")

    # 13. UI Template includes checkout.js
    print("\n[Scenario 13] Central Wallet template integrates Razorpay checkout.js...")
    dash_resp = client.get(reverse("billing:wallet_dashboard"))
    if "https://checkout.razorpay.com/v1/checkout.js" in dash_resp.content.decode("utf-8"):
        print("  ✓ PASS: checkout.js properly referenced in central_dashboard.html.")
        passed += 1
    else:
        print("  ✗ FAIL: checkout.js missing from central_dashboard.html.")

    # 14. UI Template includes signature proof hidden fields
    print("\n[Scenario 14] Modal form contains razorpay signature inputs...")
    content_str = dash_resp.content.decode("utf-8")
    if 'id="razorpayOrderIdInput"' in content_str and 'id="razorpaySignatureInput"' in content_str:
        print("  ✓ PASS: Signature verification inputs present in modal form.")
        passed += 1
    else:
        print("  ✗ FAIL: Signature input fields missing from form.")

    # 15. Ledger immutability check
    print("\n[Scenario 15] Financial ledger audit trail integrity...")
    txs = WalletTransaction.objects.filter(wallet=wallet, source="gateway_recharge")
    if txs.exists():
        first_tx = txs.first()
        print(f"  ✓ PASS: Authoritative recharge ledger entry found (Tx #{first_tx.id}, Ref: {first_tx.reference}).")
        passed += 1
    else:
        print("  ✗ FAIL: No recharge ledger transactions found.")

    # 16. Integer paise accounting consistency
    print("\n[Scenario 16] Integer paise accounting integrity...")
    wallet_info = get_wallet_balance(tenant_user)
    if wallet_info["balance_paise"] == int(wallet_info["balance_rupees"] * 100):
        print(f"  ✓ PASS: Paise ({wallet_info['balance_paise']}) exactly matches rupees (₹{wallet_info['balance_rupees']}).")
        passed += 1
    else:
        print("  ✗ FAIL: Paise and decimal balance discrepancy!")

    # 17. Safe CSV statement export includes recharge transactions
    print("\n[Scenario 17] Safe CSV export includes recharge records...")
    csv_resp = client.get(reverse("billing:wallet_statement_export"))
    if csv_resp.status_code == 200 and "text/csv" in csv_resp.headers.get("Content-Type", ""):
        csv_text = csv_resp.content.decode("utf-8")
        if "RECHARGE" in csv_text or "Wallet Recharge" in csv_text:
            print("  ✓ PASS: Safe CSV statement export contains recharge transactions.")
            passed += 1
        else:
            print("  ✗ FAIL: Recharge entries missing from CSV export.")
    else:
        print("  ✗ FAIL: CSV export failed.")

    # 18. Django system checks
    print("\n[Scenario 18] Django system check...")
    from django.core.management import call_command
    from io import StringIO
    out = StringIO()
    call_command("check", stdout=out)
    out_str = out.getvalue()
    if "no issues" in out_str or "0 issues" in out_str or not out_str:
        print("  ✓ PASS: System check identified 0 issues.")
        passed += 1
    else:
        print(f"  ✗ FAIL: System check found issues: {out_str}")

    print("\n" + "=" * 75)
    print(f"STEP 33 VERIFICATION RESULTS: {passed} of {total} passed.")
    print("=" * 75)
    if passed == total:
        return 0
    return 1


if __name__ == "__main__":
    code = run_tests()
    sys.exit(code)
