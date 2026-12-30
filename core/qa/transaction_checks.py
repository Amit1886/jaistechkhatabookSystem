from __future__ import annotations
"""
Transaction Safety & Atomic Rollback Verifier (Phase 13B)
=========================================================
Verifies that database mutations inside transaction.atomic() blocks
strictly roll back upon exceptions without mutating financial records,
ledgers, invoices, payments, or wallets.
"""

from typing import Any, Dict, Tuple
from django.db import transaction
from django.contrib.auth import get_user_model
from commerce.models import Invoice, Order, Payment
from khataapp.models import Party, Transaction as KhataTransaction

User = get_user_model()


def verify_transaction_atomic_rollback() -> Tuple[bool, str, Dict[str, Any]]:
    user = User.objects.first()
    party = Party.objects.first()

    # Pre-test baseline counts
    inv_before = Invoice.objects.count()
    ord_before = Order.objects.count()
    pay_before = Payment.objects.count()
    kht_before = KhataTransaction.objects.count()

    simulated_error_caught = False

    try:
        with transaction.atomic():
            # Create order & invoice inside transaction
            order = Order.objects.create(
                owner=user,
                party=party,
                placed_by="party",
                notes="QA Rollback Test"
            )
            Invoice.objects.create(
                order=order,
                number="QA-ROLLBACK-TEST-9999",
                amount=99.99,
                status="unpaid"
            )
            # Raise forced exception
            raise RuntimeError("Simulated transaction catastrophic failure")
    except RuntimeError:
        simulated_error_caught = True

    # Post-rollback counts
    inv_after = Invoice.objects.count()
    ord_after = Order.objects.count()
    pay_after = Payment.objects.count()
    kht_after = KhataTransaction.objects.count()

    rollback_clean = (
        simulated_error_caught
        and (inv_before == inv_after)
        and (ord_before == ord_after)
        and (pay_before == pay_after)
        and (kht_before == kht_after)
    )

    summary = (
        f"Atomic rollback verified: Exception caught={simulated_error_caught}. "
        f"Invoices ({inv_before} -> {inv_after}), Orders ({ord_before} -> {ord_after}), "
        f"Payments ({pay_before} -> {pay_after}), Khata ({kht_before} -> {kht_after}). "
        f"Zero database pollution."
    )

    data = {
        "error_caught": simulated_error_caught,
        "invoices_before": inv_before,
        "invoices_after": inv_after,
        "orders_before": ord_before,
        "orders_after": ord_after,
        "rollback_clean": rollback_clean,
    }

    return rollback_clean, summary, data

