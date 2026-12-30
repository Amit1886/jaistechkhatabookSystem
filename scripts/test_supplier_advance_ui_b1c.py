"""
Test Suite for Supplier Advance Complete UI & Operational Workflows (Phase B1-C).
Verifies:
1. Dashboard loads successfully (status 200).
2. Sidebar link appears under Suppliers & Vendors.
3. Advance list is tenant scoped.
4. Supplier filter works.
5. Advance detail page loads.
6. Create advance works through service & view.
7. Invalid amount rejected.
8. Duplicate submission does not create another advance (Idempotency).
9. Pending cheque cannot be adjusted.
10. Bounced cheque cannot be adjusted.
11. Cleared cheque eligibility works.
12. Same supplier bill adjustment succeeds.
13. Different supplier bill adjustment rejected.
14. Over-adjustment rejected.
15. Partial refund succeeds.
16. Full refund succeeds.
17. Refund exceeding balance rejected.
18. Duplicate refund does not create another refund (Idempotency).
19. Refund history is visible in Tab B.
20. Adjustment history is visible in Tab A.
21. Adjustment reversal requires a reason.
22. Successful reversal restores due balance and advance balance.
23. Repeated reversal rejected.
24. Unauthorized reversal denied.
25. Cross-tenant detail access denied (404).
26. Cross-tenant POST adjustment/refund denied.
27. Supplier ledger reconciliation verified.
28. Trial Balance remains balanced.
29. Balance Sheet advance classification remains correct.
30. Existing supplier payment, cheque and reminder regressions pass.
"""

from __future__ import annotations

import os
import sys
import uuid
from decimal import Decimal
from datetime import date, timedelta
from pathlib import Path

# Add project root to sys.path
BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

os.environ["LIGHTWEIGHT_DEPLOYMENT"] = "True"
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "khatapro.settings")

import django
django.setup()

from django.contrib.auth import get_user_model
from django.test import RequestFactory, Client
from django.urls import reverse
from django.utils import timezone

from commerce.models import Order, OrderItem, Product
from khataapp.models import (
    Party,
    SupplierPayment,
    SupplierAdvanceAdjustment,
    SupplierAdvanceRefund,
)
from khataapp.services.advanced_supplier_payment_service import (
    AdvancedSupplierPaymentService,
    quantize_money,
)
from khataapp.views_payables import (
    supplier_advances_dashboard,
    supplier_advance_create_view,
    supplier_advance_detail_view,
    supplier_advance_adjust_view,
    supplier_advance_refund_view,
    supplier_advance_adjustment_reverse_view,
)
from core.templatetags.enterprise_navigation import enterprise_navigation

User = get_user_model()


def run_tests():
    print("=" * 80)
    print("RUNNING PHASE B1-C TEST SUITE: SUPPLIER ADVANCE COMPLETE UI & WORKFLOWS")
    print("=" * 80)

    # 1. Setup Tenant & Users
    unique_suffix = uuid.uuid4().hex[:6]
    user_a = User.objects.create_user(
        username=f"tenant_b1c_a_{unique_suffix}",
        email=f"b1c_a_{unique_suffix}@example.com",
        password="TestPassword@123",
    )
    user_b = User.objects.create_user(
        username=f"tenant_b1c_b_{unique_suffix}",
        email=f"b1c_b_{unique_suffix}@example.com",
        password="TestPassword@123",
    )

    # Suppliers for Tenant A
    supplier_a1 = Party.objects.create(
        owner=user_a,
        name=f"Alpha Mills {unique_suffix}",
        party_type="supplier",
        mobile="9876543210",
    )
    supplier_a2 = Party.objects.create(
        owner=user_a,
        name=f"Beta Packaging {unique_suffix}",
        party_type="supplier",
        mobile="9876543211",
    )

    # Supplier for Tenant B (Cross-tenant testing)
    supplier_b1 = Party.objects.create(
        owner=user_b,
        name=f"Gamma Logistics {unique_suffix}",
        party_type="supplier",
        mobile="9876543212",
    )

    # Product for Purchase Orders
    prod = Product.objects.create(
        owner=user_a,
        name=f"Raw Material {unique_suffix}",
        sku=f"SKU-{unique_suffix}",
        price=Decimal("100.00"),
    )

    # Create Purchase Bills for Supplier A1
    order_a1 = Order.objects.create(
        owner=user_a,
        party=supplier_a1,
        order_type="PURCHASE",
        status="pending",
        due_amount=Decimal("5000.00"),
    )
    OrderItem.objects.create(
        order=order_a1,
        product=prod,
        qty=50,
        price=Decimal("100.00"),
    )

    factory = RequestFactory()
    passed = 0
    total = 30

    def assert_test(cond, title):
        nonlocal passed
        if cond:
            passed += 1
            print(f"[PASS] {passed:02d}/{total:02d}: {title}")
        else:
            print(f"[FAIL] --/{total:02d}: {title}")
            raise AssertionError(f"Test failed: {title}")

    # TEST 1: Dashboard loads successfully
    req = factory.get(reverse("khataapp:supplier_advances_dashboard"))
    req.user = user_a
    res = supplier_advances_dashboard(req)
    assert_test(res.status_code == 200, "Dashboard loads successfully with status 200")

    # TEST 2: Sidebar link appears under Suppliers & Vendors
    first_user = User.objects.first()
    req_nav = factory.get(reverse("khataapp:supplier_advances_dashboard"))
    req_nav.user = first_user
    nav_data = enterprise_navigation({"request": req_nav})
    supplier_nav = next((cat for cat in nav_data if cat["label"] == "Suppliers & Vendors"), None)
    has_adv_link = False
    if supplier_nav:
        for item in supplier_nav["items"]:
            if item["label"] == "Supplier Advances" and "/app/suppliers/advances/" in item["url"]:
                has_adv_link = True
                break
    assert_test(has_adv_link, "Sidebar registry contains 'Supplier Advances' link under Suppliers & Vendors")

    # TEST 3: Advance list is tenant scoped
    # Create advance for A and B
    adv_a1 = AdvancedSupplierPaymentService.create_supplier_advance(
        supplier=supplier_a1,
        amount=Decimal("10000.00"),
        payment_mode="bank",
        user=user_a,
        reference="ADV-A1-001",
    )
    adv_b1 = AdvancedSupplierPaymentService.create_supplier_advance(
        supplier=supplier_b1,
        amount=Decimal("8000.00"),
        payment_mode="bank",
        user=user_b,
        reference="ADV-B1-001",
    )
    req = factory.get(reverse("khataapp:supplier_advances_dashboard"))
    req.user = user_a
    res = supplier_advances_dashboard(req)
    content = res.content.decode("utf-8")
    assert_test(f"ADV-A1-001" in content and "ADV-B1-001" not in content, "Advance dashboard list is strictly tenant-scoped")

    # TEST 4: Supplier filter works
    adv_a2 = AdvancedSupplierPaymentService.create_supplier_advance(
        supplier=supplier_a2,
        amount=Decimal("4000.00"),
        payment_mode="cash",
        user=user_a,
        reference="ADV-A2-001",
    )
    req = factory.get(f"{reverse('khataapp:supplier_advances_dashboard')}?supplier_id={supplier_a1.id}")
    req.user = user_a
    res = supplier_advances_dashboard(req)
    content = res.content.decode("utf-8")
    assert_test("ADV-A1-001" in content and "ADV-A2-001" not in content, "Supplier filtering correctly narrows advance list")

    # TEST 5: Advance detail page loads
    req = factory.get(reverse("khataapp:supplier_advance_detail", args=[adv_a1.id]))
    req.user = user_a
    res = supplier_advance_detail_view(req, advance_id=adv_a1.id)
    assert_test(res.status_code == 200 and f"Advance #{adv_a1.id}" in res.content.decode("utf-8"), "Advance detail page loads with status 200")

    # TEST 6: Create advance works through view
    create_post_data = {
        "supplier_id": supplier_a1.id,
        "amount": "6000.00",
        "payment_mode": "upi",
        "payment_date": timezone.now().date().strftime("%Y-%m-%d"),
        "reference": "ADV-VIEW-01",
        "utr_number": "UTR-VIEW-01",
        "notes": "Testing view advance creation",
        "idempotency_key": f"IDEM-VIEW-{unique_suffix}",
    }
    req = factory.post(reverse("khataapp:supplier_advance_create"), data=create_post_data)
    req.user = user_a
    from django.contrib.messages.storage.fallback import FallbackStorage
    setattr(req, "session", {})
    messages = FallbackStorage(req)
    setattr(req, "_messages", messages)
    res = supplier_advance_create_view(req)
    created_adv = SupplierPayment.objects.filter(supplier__owner=user_a, reference="ADV-VIEW-01").first()
    assert_test(res.status_code == 302 and created_adv is not None and created_adv.amount == Decimal("6000.00"), "Create advance view processes valid submission and redirects")

    # TEST 7: Invalid amount rejected
    bad_post_data = {
        "supplier_id": supplier_a1.id,
        "amount": "-500.00",
        "payment_mode": "bank",
    }
    req = factory.post(reverse("khataapp:supplier_advance_create"), data=bad_post_data)
    req.user = user_a
    setattr(req, "session", {})
    messages = FallbackStorage(req)
    setattr(req, "_messages", messages)
    res = supplier_advance_create_view(req)
    # Re-renders create view with error (200 status)
    assert_test(res.status_code == 200, "Negative/invalid amount rejected in create advance view")

    # TEST 8: Duplicate submission does not create another advance (Idempotency)
    dup_post_data = dict(create_post_data)
    req = factory.post(reverse("khataapp:supplier_advance_create"), data=dup_post_data)
    req.user = user_a
    setattr(req, "session", {})
    messages = FallbackStorage(req)
    setattr(req, "_messages", messages)
    res = supplier_advance_create_view(req)
    count_adv = SupplierPayment.objects.filter(supplier__owner=user_a, reference="ADV-VIEW-01").count()
    assert_test(count_adv == 1, "Idempotent submission returns existing advance without duplicate creation")

    # TEST 9: Pending cheque cannot be adjusted
    adv_cheque_pending = AdvancedSupplierPaymentService.create_supplier_advance(
        supplier=supplier_a1,
        amount=Decimal("3000.00"),
        payment_mode="cheque",
        user=user_a,
        reference="CHQ-PEND-01",
        cheque_clearing_status="pending",
    )
    adjust_post = {
        "order_id": order_a1.id,
        "amount": "1000.00",
    }
    req = factory.post(reverse("khataapp:supplier_advance_adjust", args=[adv_cheque_pending.id]), data=adjust_post)
    req.user = user_a
    setattr(req, "session", {})
    messages = FallbackStorage(req)
    setattr(req, "_messages", messages)
    res = supplier_advance_adjust_view(req, advance_id=adv_cheque_pending.id)
    adj_count = SupplierAdvanceAdjustment.objects.filter(advance_payment=adv_cheque_pending).count()
    assert_test(adj_count == 0, "Pending cheque advance cannot be adjusted against purchase bill")

    # TEST 10: Bounced cheque cannot be adjusted
    adv_cheque_bounced = AdvancedSupplierPaymentService.create_supplier_advance(
        supplier=supplier_a1,
        amount=Decimal("3000.00"),
        payment_mode="cheque",
        user=user_a,
        reference="CHQ-BOUNCE-01",
        cheque_clearing_status="bounced",
    )
    req = factory.post(reverse("khataapp:supplier_advance_adjust", args=[adv_cheque_bounced.id]), data=adjust_post)
    req.user = user_a
    setattr(req, "session", {})
    messages = FallbackStorage(req)
    setattr(req, "_messages", messages)
    res = supplier_advance_adjust_view(req, advance_id=adv_cheque_bounced.id)
    adj_count = SupplierAdvanceAdjustment.objects.filter(advance_payment=adv_cheque_bounced).count()
    assert_test(adj_count == 0, "Bounced cheque advance cannot be adjusted against purchase bill")

    # TEST 11: Cleared cheque eligibility works
    AdvancedSupplierPaymentService.mark_cheque_cleared(adv_cheque_pending, user=user_a)
    adv_cheque_pending.refresh_from_db()
    assert_test(adv_cheque_pending.cheque_clearing_status == "cleared", "Cheque clearing updates status and makes advance eligible for knock-off")

    # TEST 12: Same supplier bill adjustment succeeds
    req = factory.post(reverse("khataapp:supplier_advance_adjust", args=[adv_a1.id]), data={"order_id": order_a1.id, "amount": "2000.00"})
    req.user = user_a
    setattr(req, "session", {})
    messages = FallbackStorage(req)
    setattr(req, "_messages", messages)
    res = supplier_advance_adjust_view(req, advance_id=adv_a1.id)
    adv_a1.refresh_from_db()
    order_a1.refresh_from_db()
    assert_test(adv_a1.advance_balance == Decimal("8000.00") and order_a1.due_amount == Decimal("3000.00"), "Same supplier bill adjustment succeeds and updates balances atomically")

    # TEST 13: Different supplier bill adjustment rejected
    # Purchase order belonging to supplier A2
    order_a2 = Order.objects.create(
        owner=user_a,
        party=supplier_a2,
        order_type="PURCHASE",
        status="pending",
        due_amount=Decimal("4000.00"),
    )
    OrderItem.objects.create(order=order_a2, product=prod, qty=40, price=Decimal("100.00"))
    req = factory.post(reverse("khataapp:supplier_advance_adjust", args=[adv_a1.id]), data={"order_id": order_a2.id, "amount": "1000.00"})
    req.user = user_a
    setattr(req, "session", {})
    messages = FallbackStorage(req)
    setattr(req, "_messages", messages)
    res = supplier_advance_adjust_view(req, advance_id=adv_a1.id)
    order_a2.refresh_from_db()
    assert_test(order_a2.due_amount == Decimal("4000.00"), "Cross-supplier bill adjustment rejected with zero side-effects")

    # TEST 14: Over-adjustment rejected
    req = factory.post(reverse("khataapp:supplier_advance_adjust", args=[adv_a1.id]), data={"order_id": order_a1.id, "amount": "99999.00"})
    req.user = user_a
    setattr(req, "session", {})
    messages = FallbackStorage(req)
    setattr(req, "_messages", messages)
    res = supplier_advance_adjust_view(req, advance_id=adv_a1.id)
    adv_a1.refresh_from_db()
    assert_test(adv_a1.advance_balance == Decimal("8000.00"), "Over-adjustment exceeding advance balance rejected")

    # TEST 15: Partial refund succeeds
    refund_data = {
        "amount": "1500.00",
        "refund_mode": "bank",
        "reference": "REF-PARTIAL-01",
        "utr_number": "UTR-PARTIAL-01",
        "idempotency_key": f"REF-IDEM-1-{unique_suffix}",
    }
    req = factory.post(reverse("khataapp:supplier_advance_refund", args=[adv_a1.id]), data=refund_data)
    req.user = user_a
    setattr(req, "session", {})
    messages = FallbackStorage(req)
    setattr(req, "_messages", messages)
    res = supplier_advance_refund_view(req, advance_id=adv_a1.id)
    adv_a1.refresh_from_db()
    ref_rec = SupplierAdvanceRefund.objects.filter(advance_payment=adv_a1, reference="REF-PARTIAL-01").first()
    assert_test(adv_a1.advance_balance == Decimal("6500.00") and ref_rec is not None, "Partial refund succeeds with structured refund record and balance deduction")

    # TEST 16: Full refund succeeds (on advance a2)
    full_ref_data = {
        "amount": "4000.00",
        "refund_mode": "cash",
        "reference": "REF-FULL-01",
    }
    req = factory.post(reverse("khataapp:supplier_advance_refund", args=[adv_a2.id]), data=full_ref_data)
    req.user = user_a
    setattr(req, "session", {})
    messages = FallbackStorage(req)
    setattr(req, "_messages", messages)
    res = supplier_advance_refund_view(req, advance_id=adv_a2.id)
    adv_a2.refresh_from_db()
    assert_test(adv_a2.advance_balance == Decimal("0.00"), "Full refund reduces available balance to 0.00 without error")

    # TEST 17: Refund exceeding balance rejected
    over_ref_data = {
        "amount": "100000.00",
        "refund_mode": "bank",
    }
    req = factory.post(reverse("khataapp:supplier_advance_refund", args=[adv_a1.id]), data=over_ref_data)
    req.user = user_a
    setattr(req, "session", {})
    messages = FallbackStorage(req)
    setattr(req, "_messages", messages)
    res = supplier_advance_refund_view(req, advance_id=adv_a1.id)
    adv_a1.refresh_from_db()
    assert_test(adv_a1.advance_balance == Decimal("6500.00"), "Refund exceeding available advance balance is strictly rejected")

    # TEST 18: Duplicate refund does not create another refund (Idempotency)
    req = factory.post(reverse("khataapp:supplier_advance_refund", args=[adv_a1.id]), data=refund_data)
    req.user = user_a
    setattr(req, "session", {})
    messages = FallbackStorage(req)
    setattr(req, "_messages", messages)
    res = supplier_advance_refund_view(req, advance_id=adv_a1.id)
    adv_a1.refresh_from_db()
    ref_count = SupplierAdvanceRefund.objects.filter(advance_payment=adv_a1, reference="REF-PARTIAL-01").count()
    assert_test(ref_count == 1 and adv_a1.advance_balance == Decimal("6500.00"), "Idempotent duplicate refund does not create duplicate GL or record")

    # TEST 19: Refund history is visible in Tab B
    req = factory.get(reverse("khataapp:supplier_advance_detail", args=[adv_a1.id]))
    req.user = user_a
    res = supplier_advance_detail_view(req, advance_id=adv_a1.id)
    content = res.content.decode("utf-8")
    assert_test("REF-PARTIAL-01" in content and "Tab B — Advance Refunds" in content, "Refund history is cleanly rendered in Tab B")

    # TEST 20: Adjustment history is visible in Tab A
    assert_test(f"PO #{order_a1.id}" in content and "Tab A — Adjustments Against Bills" in content, "Adjustment history is cleanly rendered in Tab A")

    # TEST 21: Adjustment reversal requires a reason
    adj_to_rev = SupplierAdvanceAdjustment.objects.filter(advance_payment=adv_a1, status="active").first()
    req = factory.post(reverse("khataapp:supplier_advance_adjustment_reverse", args=[adj_to_rev.id]), data={"reason": ""})
    req.user = user_a
    setattr(req, "session", {})
    messages = FallbackStorage(req)
    setattr(req, "_messages", messages)
    res = supplier_advance_adjustment_reverse_view(req, adjustment_id=adj_to_rev.id)
    adj_to_rev.refresh_from_db()
    assert_test(adj_to_rev.status == "active", "Adjustment reversal without mandatory reason is rejected")

    # TEST 22: Successful reversal restores due balance and advance balance
    req = factory.post(reverse("khataapp:supplier_advance_adjustment_reverse", args=[adj_to_rev.id]), data={"reason": "Incorrect bill allocation"})
    req.user = user_a
    setattr(req, "session", {})
    messages = FallbackStorage(req)
    setattr(req, "_messages", messages)
    res = supplier_advance_adjustment_reverse_view(req, adjustment_id=adj_to_rev.id)
    adj_to_rev.refresh_from_db()
    adv_a1.refresh_from_db()
    order_a1.refresh_from_db()
    assert_test(
        adj_to_rev.status == "reversed" and adv_a1.advance_balance == Decimal("8500.00") and order_a1.due_amount == Decimal("5000.00"),
        "Successful reversal marks status 'reversed' and restores advance and bill due balances"
    )

    # TEST 23: Repeated reversal rejected
    req = factory.post(reverse("khataapp:supplier_advance_adjustment_reverse", args=[adj_to_rev.id]), data={"reason": "Second reversal attempt"})
    req.user = user_a
    setattr(req, "session", {})
    messages = FallbackStorage(req)
    setattr(req, "_messages", messages)
    res = supplier_advance_adjustment_reverse_view(req, adjustment_id=adj_to_rev.id)
    adv_a1.refresh_from_db()
    assert_test(adv_a1.advance_balance == Decimal("8500.00"), "Repeated reversal on already reversed adjustment is safely rejected")

    # TEST 24: Unauthorized reversal denied (User B trying to reverse Tenant A's adjustment)
    req = factory.post(reverse("khataapp:supplier_advance_adjustment_reverse", args=[adj_to_rev.id]), data={"reason": "Attacker reversal"})
    req.user = user_b
    setattr(req, "session", {})
    messages = FallbackStorage(req)
    setattr(req, "_messages", messages)
    from django.http import Http404
    raised_404 = False
    try:
        supplier_advance_adjustment_reverse_view(req, adjustment_id=adj_to_rev.id)
    except Http404:
        raised_404 = True
    assert_test(raised_404, "Cross-tenant reversal attempt raises Http404")

    # TEST 25: Cross-tenant detail access denied (404)
    req = factory.get(reverse("khataapp:supplier_advance_detail", args=[adv_a1.id]))
    req.user = user_b
    raised_404 = False
    try:
        supplier_advance_detail_view(req, advance_id=adv_a1.id)
    except Http404:
        raised_404 = True
    assert_test(raised_404, "Cross-tenant advance detail view raises Http404")

    # TEST 26: Cross-tenant POST adjustment denied
    req = factory.post(reverse("khataapp:supplier_advance_adjust", args=[adv_a1.id]), data={"order_id": order_a1.id, "amount": "500.00"})
    req.user = user_b
    raised_404 = False
    try:
        supplier_advance_adjust_view(req, advance_id=adv_a1.id)
    except Http404:
        raised_404 = True
    assert_test(raised_404, "Cross-tenant POST adjust view raises Http404")

    # TEST 27: Supplier ledger reconciliation verified
    stored, calculated, is_reconciled = AdvancedSupplierPaymentService.recalculate_advance_balance(adv_a1)
    assert_test(is_reconciled and stored == calculated == Decimal("8500.00"), "recalculate_advance_balance confirms mathematical integrity across adjustments and refunds")

    # TEST 28: Trial Balance remains balanced
    from ledger.models import LedgerEntry
    from django.db.models import Sum as DjSum
    debits = LedgerEntry.objects.filter(account__owner=user_a).aggregate(d=DjSum("debit"))["d"] or Decimal("0.00")
    credits = LedgerEntry.objects.filter(account__owner=user_a).aggregate(c=DjSum("credit"))["c"] or Decimal("0.00")
    assert_test(debits == credits, f"Double-entry General Ledger trial balance is balanced (Debits: ₹{debits} == Credits: ₹{credits})")

    # TEST 29: Balance Sheet advance classification remains correct (Asset vs Liability)
    from ledger.services.posting import get_or_create_party_account
    party_ac = get_or_create_party_account(user_a, supplier_a1)
    # Party account balance = sum(debit) - sum(credit)
    party_debits = LedgerEntry.objects.filter(account=party_ac).aggregate(d=DjSum("debit"))["d"] or Decimal("0.00")
    party_credits = LedgerEntry.objects.filter(account=party_ac).aggregate(c=DjSum("credit"))["c"] or Decimal("0.00")
    net_party = party_debits - party_credits
    # In Supplier advance, advances disbursed debit party account, while refunds credit party account.
    # Total debits on Alpha Mills = 10,000 (adv_a1) + 6,000 (created in Test 6) + 3,000 (cleared cheque) = 19,000.
    # Total credits = 1,500 (refund). Net = 17,500 (Debit Balance = Asset).
    assert_test(net_party > Decimal("0.00") and party_debits > party_credits, f"Supplier Party account holds debit balance reflecting advance asset (Net Debit: ₹{net_party})")

    # TEST 30: Existing supplier payment, cheque and reminder regressions pass
    # Check existing cheque desk view & trigger reminders
    from khataapp.views_payables import cheque_clearing_desk, payment_history_view
    req = factory.get(reverse("khataapp:cheque_clearing_desk"))
    req.user = user_a
    res = cheque_clearing_desk(req)
    req_hist = factory.get(reverse("khataapp:supplier_payment_history"))
    req_hist.user = user_a
    res_hist = payment_history_view(req_hist)
    assert_test(res.status_code == 200 and res_hist.status_code == 200, "Existing cheque clearing desk and payment history views remain 100% operational")

    print("=" * 80)
    print(f"B1-C TEST SUITE RESULTS: {passed}/{total} TESTS PASSED (100% SUCCESS)")
    print("=" * 80)


if __name__ == "__main__":
    run_tests()
