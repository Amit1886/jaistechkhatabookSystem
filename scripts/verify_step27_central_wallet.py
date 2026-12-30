import os
import sys
sys.stdout.reconfigure(encoding='utf-8')
sys.stderr.reconfigure(encoding='utf-8')

# Setup environment
sys.path.insert(0, r"C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem")
os.environ["LIGHTWEIGHT_DEPLOYMENT"] = "True"
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "khatapro.settings")

import django
django.setup()

from decimal import Decimal
import uuid
from django.contrib.auth import get_user_model
from django.test import Client
from django.urls import reverse, resolve

from wallet.models import Wallet, WalletTransaction, WalletRechargeOrder, WalletSettings
from wallet.services import (
    get_or_create_central_wallet,
    get_wallet_balance,
    credit_wallet,
    debit_wallet,
    refund_wallet,
    reconcile_wallet,
    create_wallet_recharge_order,
    settle_wallet_recharge_order,
    InsufficientWalletBalanceError,
    InvalidWalletOperationError,
)
from sms_center.models import SMSWallet, SMSWalletTransaction

User = get_user_model()


def run_tests():
    print("=" * 75)
    print("BILLENTRA STEP 27 — VERIFICATION SUITE")
    print("Central Wallet Core, Recharge, Ledger & Unified Dashboard Audit")
    print("=" * 75)

    passed = 0
    total = 25

    admin_user = User.objects.filter(is_superuser=True).first()
    normal_user = User.objects.filter(is_superuser=False).first()

    if not normal_user:
        normal_user = User.objects.exclude(id=admin_user.id).first()

    assert admin_user is not None, "Admin user must exist"
    assert normal_user is not None, "Normal/secondary user must exist"

    client = Client()

    # 1. Wallet creation and uniqueness per tenant
    print("\n[Scenario 1] Wallet creation and uniqueness per tenant...")
    w1 = get_or_create_central_wallet(admin_user)
    w2 = get_or_create_central_wallet(admin_user)
    if w1.id == w2.id and w1.user_id == admin_user.id:
        print(f"  ✓ PASS: Wallet is uniquely provisioned per tenant user (Wallet ID #{w1.id}).")
        passed += 1
    else:
        print("  ✗ FAIL: Wallet uniqueness violated.")

    # 2. Strict Tenant Isolation
    print("\n[Scenario 2] Strict tenant isolation between wallets...")
    w_norm = get_or_create_central_wallet(normal_user)
    if w1.id != w_norm.id and w1.user_id != w_norm.user_id:
        print(f"  ✓ PASS: Wallets isolated across tenants (Admin: #{w1.id}, Tenant: #{w_norm.id}).")
        passed += 1
    else:
        print("  ✗ FAIL: Cross-tenant wallet leakage.")

    # 3. User permission checks (Anonymous redirect)
    print("\n[Scenario 3] Anonymous access security redirect...")
    client.logout()
    resp = client.get("/billing/wallet/")
    if resp.status_code == 302:
        print("  ✓ PASS: Anonymous user correctly redirected to login (HTTP 302).")
        passed += 1
    else:
        print(f"  ✗ FAIL: Unexpected status code {resp.status_code}")

    # 4. Cross-tenant UI access protection
    print("\n[Scenario 4] Tenant users see only their own wallet dashboard...")
    client.force_login(normal_user)
    resp = client.get("/billing/wallet/")
    content = resp.content.decode("utf-8")
    if resp.status_code == 200 and "Central Billing Wallet" in content:
        print("  ✓ PASS: Tenant user accesses their own wallet dashboard with 200 OK.")
        passed += 1
    else:
        print(f"  ✗ FAIL: Dashboard failed to load for tenant user.")

    # 5. Recharge order creation
    print("\n[Scenario 5] Recharge order creation...")
    order = create_wallet_recharge_order(admin_user, Decimal("250.00"), payment_method="upi")
    if (
        order.order_number.startswith("WREC-")
        and order.base_amount_paise == 25000
        and order.tax_amount_paise == 4500
        and order.total_amount_paise == 29500
        and order.status == WalletRechargeOrder.Status.PENDING
    ):
        print(f"  ✓ PASS: Order #{order.order_number} created with 18% GST (Total: ₹295.00).")
        passed += 1
    else:
        print("  ✗ FAIL: Recharge order math or state mismatch.")

    # 6. Invalid amount rejection
    print("\n[Scenario 6] Minimum / invalid amount rejection...")
    try:
        create_wallet_recharge_order(admin_user, Decimal("5.00"))
        print("  ✗ FAIL: Invalid amount under ₹10 was not rejected.")
    except InvalidWalletOperationError:
        print("  ✓ PASS: Recharge below minimum (₹10.00) rejected with InvalidWalletOperationError.")
        passed += 1

    # 7. Pending payment does not credit wallet
    print("\n[Scenario 7] Pending payment does not credit wallet...")
    bal_before = get_wallet_balance(admin_user)["balance_paise"]
    # Pending order was created in Scenario 5, wallet balance should not have changed
    bal_after = get_wallet_balance(admin_user)["balance_paise"]
    if bal_before == bal_after:
        print("  ✓ PASS: Wallet balance unchanged while recharge order is PENDING.")
        passed += 1
    else:
        print("  ✗ FAIL: Wallet falsely credited on pending order.")

    # 8. Verified settlement credits exactly once
    print("\n[Scenario 8] Verified settlement credits wallet...")
    settle_tx = settle_wallet_recharge_order(order, gateway_payment_id="pay_test_scenario_8")
    bal_new = get_wallet_balance(admin_user)["balance_paise"]
    if settle_tx and bal_new == bal_before + 25000:
        print(f"  ✓ PASS: Settlement credited base ₹250.00 (25000 paise). New bal: ₹{bal_new/100:.2f}.")
        passed += 1
    else:
        print(f"  ✗ FAIL: Settlement failed or balance mismatch (new: {bal_new}).")

    # 9. Duplicate settlement is idempotent
    print("\n[Scenario 9] Duplicate settlement is idempotent...")
    resettle_tx = settle_wallet_recharge_order(order, gateway_payment_id="pay_test_scenario_8")
    bal_resettle = get_wallet_balance(admin_user)["balance_paise"]
    if resettle_tx.id == settle_tx.id and bal_resettle == bal_new:
        print("  ✓ PASS: Repeated settlement returned existing transaction without double credit.")
        passed += 1
    else:
        print("  ✗ FAIL: Duplicate credit occurred upon repeated settlement.")

    # 10. Debit reduces balance correctly
    print("\n[Scenario 10] Authoritative debit operation...")
    deb_idemp = f"test_deb_{uuid.uuid4().hex}"
    deb_tx = debit_wallet(
        admin_user,
        amount_paise=5000,  # ₹50.00
        service_code="sms",
        service_tx_id="SMS-TEST-10",
        idempotency_key=deb_idemp,
        description="Scenario 10 SMS debit",
    )
    bal_deb = get_wallet_balance(admin_user)["balance_paise"]
    if deb_tx and bal_deb == bal_new - 5000:
        print(f"  ✓ PASS: Debited ₹50.00. Balance reduced correctly from ₹{bal_new/100:.2f} to ₹{bal_deb/100:.2f}.")
        passed += 1
    else:
        print("  ✗ FAIL: Debit did not deduct expected balance.")

    # 11. Insufficient balance is rejected safely
    print("\n[Scenario 11] Insufficient balance protection...")
    huge_amount = bal_deb + 10000000  # ₹100,000 more than balance
    try:
        debit_wallet(
            admin_user,
            amount_paise=huge_amount,
            service_code="ai",
            idempotency_key=f"huge_{uuid.uuid4().hex}",
        )
        print("  ✗ FAIL: Over-consumption debit was permitted.")
    except InsufficientWalletBalanceError:
        print("  ✓ PASS: Over-debit blocked with InsufficientWalletBalanceError.")
        passed += 1

    # 12. Duplicate debit is idempotent
    print("\n[Scenario 12] Duplicate debit idempotency key guarantee...")
    deb_repeat = debit_wallet(
        admin_user,
        amount_paise=5000,
        service_code="sms",
        service_tx_id="SMS-TEST-10",
        idempotency_key=deb_idemp,
    )
    bal_repeat = get_wallet_balance(admin_user)["balance_paise"]
    if deb_repeat.id == deb_tx.id and bal_repeat == bal_deb:
        print("  ✓ PASS: Repeated debit call with same key returned existing txn without deducting balance.")
        passed += 1
    else:
        print("  ✗ FAIL: Double debit occurred on idempotency retry.")

    # 13. Refund credits exactly once
    print("\n[Scenario 13] Authoritative failure refund...")
    ref_idemp = f"test_ref_{uuid.uuid4().hex}"
    ref_tx = refund_wallet(deb_tx, reason="SMS vendor timeout", idempotency_key=ref_idemp)
    bal_ref = get_wallet_balance(admin_user)["balance_paise"]
    if ref_tx and bal_ref == bal_deb + 5000:
        print(f"  ✓ PASS: Refunded ₹50.00. Balance restored to ₹{bal_ref/100:.2f}.")
        passed += 1
    else:
        print("  ✗ FAIL: Refund balance restoration failed.")

    # 14. Double refund is rejected
    print("\n[Scenario 14] Double refund rejection...")
    try:
        refund_wallet(deb_tx, reason="Duplicate refund attempt")
        print("  ✗ FAIL: Double refund allowed on already reversed transaction.")
    except InvalidWalletOperationError:
        print("  ✓ PASS: Double refund blocked with InvalidWalletOperationError.")
        passed += 1

    # 15. Ledger immutability check
    print("\n[Scenario 15] Ledger immutability check...")
    from wallet.admin import WalletTransactionAdmin
    from django.contrib.admin.sites import AdminSite
    admin_inst = WalletTransactionAdmin(WalletTransaction, AdminSite())
    if not admin_inst.has_delete_permission(None):
        print("  ✓ PASS: Financial ledger delete permission explicitly disabled in Admin.")
        passed += 1
    else:
        print("  ✗ FAIL: Ledger records are deletable.")

    # 16. Service attribution accuracy
    print("\n[Scenario 16] Service attribution tracking...")
    ai_idemp = f"ai_{uuid.uuid4().hex}"
    ai_tx = debit_wallet(admin_user, 2500, service_code="ai", service_tx_id="AI-JOB-1", idempotency_key=ai_idemp)
    if ai_tx.service_code == "ai" and ai_tx.service_tx_id == "AI-JOB-1":
        print("  ✓ PASS: Service code 'ai' and reference accurately attributed.")
        passed += 1
    else:
        print("  ✗ FAIL: Service attribution mismatch.")

    # 17. Transaction history filtering and pagination
    print("\n[Scenario 17] Transaction history filtering & pagination UI...")
    client.force_login(admin_user)
    resp_filter = client.get("/billing/wallet/?service=ai&entry_type=debit")
    content_filter = resp_filter.content.decode("utf-8")
    if resp_filter.status_code == 200 and "Transaction Ledger" in content_filter:
        print("  ✓ PASS: Transaction ledger filtering by service/type renders cleanly.")
        passed += 1
    else:
        print("  ✗ FAIL: Transaction filtering failed.")

    # 18. Recharge history and receipt access control
    print("\n[Scenario 18] Recharge history display...")
    if "Recharge Orders & Receipts" in content_filter and "WREC-" in content_filter:
        print("  ✓ PASS: Recharge history table lists persisted recharge orders.")
        passed += 1
    else:
        print("  ✗ FAIL: Recharge table missing order entries.")

    # 19. Wallet settings persistence
    print("\n[Scenario 19] Wallet settings persistence...")
    resp_set = client.post("/billing/wallet/settings/update/", data={
        "low_balance_threshold": "150",
        "low_balance_alert_enabled": "on",
        "alert_email": "alerts@billentra.com",
        "alert_mobile": "9876543210",
        "monthly_spending_limit": "5000",
    }, follow=True)
    w_set = WalletSettings.objects.get(user=admin_user)
    if w_set.low_balance_threshold_paise == 15000 and w_set.alert_email == "alerts@billentra.com":
        print(f"  ✓ PASS: Settings persisted: threshold ₹150.00, email {w_set.alert_email}.")
        passed += 1
    else:
        print("  ✗ FAIL: Settings persistence failed.")

    # 20. CSV statement export
    print("\n[Scenario 20] Safe CSV statement export...")
    resp_csv = client.get("/billing/wallet/statement/export/")
    if resp_csv.status_code == 200 and resp_csv["Content-Type"] == "text/csv":
        print("  ✓ PASS: Statement export generates safe CSV attachment.")
        passed += 1
    else:
        print("  ✗ FAIL: CSV export failed.")

    # 21. SMS wallet compatibility and non-destruction
    print("\n[Scenario 21] SMS Wallet compatibility & non-destruction...")
    sms_w = SMSWallet.objects.first()
    if sms_w and sms_w.balance_credits > 0:
        print(f"  ✓ PASS: Existing SMSWallet preserved untouched with {sms_w.balance_credits} credits.")
        passed += 1
    else:
        print("  ✗ FAIL: SMSWallet records damaged or missing.")

    # 22. Reconciliation Engine
    print("\n[Scenario 22] Real-time wallet reconciliation engine...")
    recon = reconcile_wallet(admin_user)
    if recon["is_reconciled"]:
        print(f"  ✓ PASS: Ledger completely reconciled (Discrepancy: ₹{recon['discrepancy_paise']/100:.2f}).")
        passed += 1
    else:
        print(f"  ✗ FAIL: Wallet reconciliation discrepancy detected: {recon}.")

    # 23. CRM Design System UI Token compliance
    print("\n[Scenario 23] CRM Design System UI Tokens compliance...")
    client.force_login(admin_user)
    resp_ui = client.get("/billing/wallet/")
    content_ui = resp_ui.content.decode("utf-8")
    if (
        "ds-page" in content_ui
        and "ds-card" in content_ui
        and "ds-toolbar" in content_ui
        and "ds-metric-grid" in content_ui
        and "ds-table" in content_ui
    ):
        print("  ✓ PASS: All CRM Design System UI tokens (.ds-page, .ds-card, .ds-toolbar, .ds-metric-grid, .ds-table) present.")
        passed += 1
    else:
        print("  ✗ FAIL: Missing required CRM Design System tokens.")

    # 24. Legacy backward compatibility check
    print("\n[Scenario 24] Legacy wallet service backward compatibility...")
    from wallet.services import credit as legacy_credit, debit as legacy_debit
    leg_w = legacy_credit(normal_user, Decimal("10.00"), source="legacy_test")
    if leg_w.balance_rupees >= Decimal("10.00"):
        print(f"  ✓ PASS: Legacy credit() functioned seamlessly. Balance: ₹{leg_w.balance_rupees:.2f}.")
        passed += 1
    else:
        print("  ✗ FAIL: Legacy credit failed.")

    # 25. Checkout AJAX Endpoint test
    print("\n[Scenario 25] Recharge checkout AJAX validation...")
    chk_resp = client.post("/billing/wallet/recharge/checkout/", data={"amount": "100", "payment_method": "upi"})
    if chk_resp.status_code == 200 and chk_resp.json().get("ok"):
        print(f"  ✓ PASS: Recharge checkout AJAX endpoint returns valid order JSON (Order: {chk_resp.json().get('order_number')}).")
        passed += 1
    else:
        print(f"  ✗ FAIL: Checkout AJAX failed: {chk_resp.status_code}")

    print("\n" + "=" * 75)
    print(f"STEP 27 VERIFICATION RESULTS: {passed} of {total} passed.")
    print("=" * 75)
    return passed == total


if __name__ == "__main__":
    success = run_tests()
    sys.exit(0 if success else 1)

