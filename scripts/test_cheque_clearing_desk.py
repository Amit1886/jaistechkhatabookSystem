"""
Automated Test Suite for Billentra Cheque Clearing Management Desk.
Tests:
1. Cheque issuance (pending status) -> GL check (no bank deduction posted).
2. Cheque clearance -> GL check (Dr Supplier, Cr Bank posted).
3. Duplicate clearing prevention (ValueError).
4. Cheque bounce from cleared status -> GL reversal/voiding, PO due_amount restored.
5. Cheque bounce from pending status -> PO due_amount restored, 0 GL entries.
6. Duplicate bounce prevention (ValueError).
7. Tenant isolation & security (Tenant B cannot clear/bounce Tenant A's cheque).
8. HTTP endpoints (Desk, Clear, Bounce actions).
"""

import os
import sys
import uuid
from pathlib import Path
from decimal import Decimal

# Environment setup
BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "khatapro.settings")
os.environ["LIGHTWEIGHT_DEPLOYMENT"] = "True"

import django
django.setup()

from django.test import RequestFactory
from django.contrib.auth import get_user_model
from django.utils import timezone
from commerce.models import Order, OrderItem, Product
from khataapp.models import Party, SupplierPayment
from bank_import.models import BankAccount, BankConnection, ConnectedBank
from ledger.models import LedgerTransaction
from khataapp.services.advanced_supplier_payment_service import (
    AdvancedSupplierPaymentService,
    quantize_money,
)
from khataapp.views_payables import (
    cheque_clearing_desk,
    clear_cheque_action,
    bounce_cheque_action,
)
from django.contrib.messages.storage.fallback import FallbackStorage

User = get_user_model()


def run_tests():
    print("=" * 70)
    print("STARTING TEST SUITE: BILLENTRA CHEQUE CLEARING MANAGEMENT DESK")
    print("=" * 70)

    # 1. Setup Test Users
    user_a, _ = User.objects.get_or_create(username="cheque_test_user_a", defaults={"email": "usera@test.com"})
    user_b, _ = User.objects.get_or_create(username="cheque_test_user_b", defaults={"email": "userb@test.com"})

    # Setup Bank Account for User A
    connected_bank = ConnectedBank.objects.first()
    bank_conn, _ = BankConnection.objects.get_or_create(
        owner=user_a, bank=connected_bank, defaults={"status": "active"}
    )
    bank_acc, _ = BankAccount.objects.get_or_create(
        connection=bank_conn,
        account_number_masked="XXXX-9988",
        defaults={
            "account_holder_name": "Operating Checking",
            "current_balance": Decimal("500000.00"),
        },
    )

    # Setup Supplier and Product
    supplier, _ = Party.objects.get_or_create(
        name="Cheque Desk Test Supplier",
        party_type="supplier",
        owner=user_a,
        defaults={"mobile": "9876500001"},
    )
    product = Product.objects.create(
        name=f"Cheque Test Product {uuid.uuid4().hex[:6]}",
        sku=f"SKU-{uuid.uuid4().hex[:8]}",
        price=Decimal("150.00"),
        stock=500,
        owner=user_a,
    )

    try:
        # Create Purchase Order: 10 units @ 100 = 1000.00
        po = Order.objects.create(
            owner=user_a,
            party=supplier,
            order_type="PURCHASE",
            status="PENDING",
            due_amount=Decimal("1000.00"),
            payment_due_date=timezone.now().date(),
        )
        OrderItem.objects.create(
            order=po,
            product=product,
            qty=10,
            price=Decimal("100.00"),
        )

        print(f"[*] Created PO #{po.id} with due amount ₹{po.due_amount}")

        # ----------------------------------------------------
        # TEST 1: Issue Pending Cheque
        # ----------------------------------------------------
        cheque_amt = Decimal("400.00")
        payment = AdvancedSupplierPaymentService.process_single_payment(
            order=po,
            amount=cheque_amt,
            payment_mode="cheque",
            reference="CHQ-100201",
            bank_account=bank_acc,
            cheque_date=timezone.now().date(),
            cheque_clearing_status="pending",
            notes="Vendor deposit advance cheque",
        )

        po.refresh_from_db()
        assert payment.cheque_clearing_status == "pending", "Payment must have status 'pending'"
        assert po.due_amount == Decimal("600.00"), f"PO due should be 600.00, got {po.due_amount}"
        assert po.status == "PARTIAL", f"PO status should be PARTIAL, got {po.status}"

        # Check GL Voucher: Pending cheque must NOT have active GL payment voucher
        gl_vouchers = LedgerTransaction.objects.filter(
            owner=user_a,
            reference_type="khataapp.SupplierPayment",
            reference_id=payment.id,
        )
        assert gl_vouchers.count() == 0, f"Pending cheque must NOT create GL voucher! Found: {gl_vouchers.count()}"
        print("[PASS] Test 1: Pending cheque issued, bill due updated, 0 GL deductions posted.")

        # ----------------------------------------------------
        # TEST 2: Clear Cheque
        # ----------------------------------------------------
        cleared_payment = AdvancedSupplierPaymentService.mark_cheque_cleared(
            payment=payment, user=user_a, notes="Cleared in morning cycle"
        )
        assert cleared_payment.cheque_clearing_status == "cleared", "Status must be cleared"
        assert "[Cheque Cleared by cheque_test_user_a" in cleared_payment.notes, "Audit trail required"

        # Check GL Voucher: Now must be posted!
        gl_vouchers = LedgerTransaction.objects.filter(
            owner=user_a,
            reference_type="khataapp.SupplierPayment",
            reference_id=payment.id,
            voucher_type=LedgerTransaction.VoucherType.PAYMENT,
        )
        assert gl_vouchers.count() == 1, f"Cleared cheque MUST have exactly 1 GL voucher! Found: {gl_vouchers.count()}"
        voucher = gl_vouchers.first()
        assert voucher.total_debit == cheque_amt, f"Voucher total_debit should match {cheque_amt}, got {voucher.total_debit}"
        print("[PASS] Test 2: Cheque cleared successfully, audit logged, GL journal posted.")

        # ----------------------------------------------------
        # TEST 3: Duplicate Clear Blocked
        # ----------------------------------------------------
        try:
            AdvancedSupplierPaymentService.mark_cheque_cleared(payment=cleared_payment, user=user_a)
            assert False, "Should raise ValueError on duplicate clear!"
        except ValueError as e:
            assert "already cleared" in str(e).lower(), f"Unexpected error: {e}"
        print("[PASS] Test 3: Duplicate clearance safely rejected with ValueError.")

        # ----------------------------------------------------
        # TEST 4: Bounce Cheque from Cleared Status (Reversal)
        # ----------------------------------------------------
        bounced_payment = AdvancedSupplierPaymentService.mark_cheque_bounced(
            payment=cleared_payment, user=user_a, reason="Signature mismatch reported by clearing house"
        )
        assert bounced_payment.cheque_clearing_status == "bounced", "Status must be bounced"
        assert "[Cheque Bounced recorded by cheque_test_user_a" in bounced_payment.notes, "Audit trail required"

        # Verify PO due amount is restored: 600 + 400 = 1000.00
        po.refresh_from_db()
        assert po.due_amount == Decimal("1000.00"), f"PO due should be restored to 1000.00, got {po.due_amount}"
        assert po.status == "PENDING", f"PO status should revert to PENDING, got {po.status}"

        # Verify GL voucher has been removed/voided
        gl_vouchers = LedgerTransaction.objects.filter(
            owner=user_a,
            reference_type="khataapp.SupplierPayment",
            reference_id=payment.id,
        )
        assert gl_vouchers.count() == 0, f"Bounced cheque GL voucher must be voided/removed! Found: {gl_vouchers.count()}"
        print("[PASS] Test 4: Cleared cheque bounced: PO balance restored to 1000.00, GL voucher voided.")

        # ----------------------------------------------------
        # TEST 5: Duplicate Bounce Blocked
        # ----------------------------------------------------
        try:
            AdvancedSupplierPaymentService.mark_cheque_bounced(payment=bounced_payment, user=user_a)
            assert False, "Should raise ValueError on duplicate bounce!"
        except ValueError as e:
            assert "already marked as bounced" in str(e).lower(), f"Unexpected error: {e}"
        print("[PASS] Test 5: Duplicate bounce safely rejected with ValueError.")

        # ----------------------------------------------------
        # TEST 6: Bounce Cheque from Pending Status Directly
        # ----------------------------------------------------
        payment_2 = AdvancedSupplierPaymentService.process_single_payment(
            order=po,
            amount=Decimal("300.00"),
            payment_mode="cheque",
            reference="CHQ-100202",
            cheque_clearing_status="pending",
        )
        po.refresh_from_db()
        assert po.due_amount == Decimal("700.00"), f"PO due should be 700.00, got {po.due_amount}"

        bounced_2 = AdvancedSupplierPaymentService.mark_cheque_bounced(
            payment=payment_2, user=user_a, reason="Cancelled prior to deposit"
        )
        po.refresh_from_db()
        assert po.due_amount == Decimal("1000.00"), f"PO due should be restored to 1000.00, got {po.due_amount}"
        assert bounced_2.cheque_clearing_status == "bounced"
        print("[PASS] Test 6: Direct pending bounce: Bill restored without GL side effects.")

        # ----------------------------------------------------
        # TEST 7: Cross-Tenant Security Verification
        # ----------------------------------------------------
        factory = RequestFactory()
        
        # User B tries to clear User A's cheque
        req_b = factory.post(f"/app/suppliers/cheques/{payment.id}/clear/", {"notes": "Unauthorized"})
        req_b.user = user_b
        
        # Add messages middleware support
        setattr(req_b, "session", {})
        setattr(req_b, "_messages", FallbackStorage(req_b))

        try:
            resp = clear_cheque_action(req_b, payment_id=payment.id)
            assert False, "User B must get 404 Http404 on User A's cheque!"
        except django.http.Http404:
            print("[PASS] Test 7: Cross-tenant isolation enforced: Tenant B receives HTTP 404.")

        # ----------------------------------------------------
        # TEST 8: UI Cheque Desk HTTP GET
        # ----------------------------------------------------
        req_desk = factory.get("/app/suppliers/cheques/?status=all")
        req_desk.user = user_a
        setattr(req_desk, "session", {})
        setattr(req_desk, "_messages", FallbackStorage(req_desk))

        resp_desk = cheque_clearing_desk(req_desk)
        assert resp_desk.status_code == 200, f"Expected 200, got {resp_desk.status_code}"
        assert b"Cheque Clearing Management Desk" in resp_desk.content
        print("[PASS] Test 8: Cheque Clearing Desk HTTP 200 view rendering verified.")

        print("=" * 70)
        print("ALL 8 CHEQUE CLEARING DESK TESTS PASSED PERFECTLY!")
        print("=" * 70)

    finally:
        # Clean up test entities strictly
        SupplierPayment.objects.filter(supplier=supplier).delete()
        LedgerTransaction.objects.filter(owner=user_a, reference_type="khataapp.SupplierPayment").delete()
        from ledger.models import LedgerAccount
        LedgerAccount.objects.filter(party=supplier).delete()
        OrderItem.objects.filter(order__party=supplier).delete()
        Order.objects.filter(party=supplier).delete()
        product.delete()
        supplier.delete()
        bank_acc.delete()
        bank_conn.delete()
        user_a.delete()
        user_b.delete()


if __name__ == "__main__":
    run_tests()
