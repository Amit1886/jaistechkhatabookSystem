"""
Advanced Supplier Payment & Payables Management Service.

Handles:
- Supplier Payables Dashboard metrics (Total Payables, Paid, Overdue, Upcoming, Aging, Mode breakdown)
- Single Purchase Bill Payment (Full & Partial payments with automatic order status/due updates)
- Multiple Bill Allocation (Lump-sum payment split across selected unpaid purchase orders)
- Split Payment (Single purchase bill paid via multiple modes: Cash + UPI + Bank)
- Maker-Checker Approval Workflow (Draft -> Submitted -> Approved -> Completed)
- Payment Commitment Management (Calendar / promised payments)
- Automatic Reminders & Notifications via NotificationService
- Verification of Razorpay/PhonePe Payout capability (Safe fallback to manual transfer)
"""

from __future__ import annotations

import uuid
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP
from typing import Any, Dict, List, Optional, Tuple

from django.db import IntegrityError, transaction
from django.db.models import F, Q, Sum
from django.utils import timezone

from ledger.services.concurrency import run_with_sqlite_lock_retry, sqlite_acquire_write_lock

from commerce.models import Order
from khataapp.models import (
    Party,
    SupplierPayment,
    SupplierAdvanceAdjustment,
    SupplierAdvanceRefund,
    PaymentCommitment,
    SupplierPaymentReminderLog,
)
from notifications.services import NotificationService


def quantize_money(val: Any) -> Decimal:
    if val is None:
        return Decimal("0.00")
    try:
        return Decimal(str(val)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    except Exception:
        return Decimal("0.00")


class AdvancedSupplierPaymentService:
    """Enterprise-grade service for all supplier disbursements and payable tracking."""

    @staticmethod
    def get_payables_dashboard_data(user, date_filter: str = "this_month", custom_start: Optional[date] = None, custom_end: Optional[date] = None) -> Dict[str, Any]:
        """
        Calculates executive KPIs and operational summaries for Accounts Payable.
        Strictly tenant-isolated by user.
        """
        today = timezone.now().date()

        # Date range resolution
        if date_filter == "today":
            start_date, end_date = today, today
        elif date_filter == "this_week":
            start_date = today - timedelta(days=today.weekday())
            end_date = start_date + timedelta(days=6)
        elif date_filter == "this_quarter":
            quarter_month = ((today.month - 1) // 3) * 3 + 1
            start_date = date(today.year, quarter_month, 1)
            end_date = today
        elif date_filter == "this_year":
            start_date = date(today.year, 1, 1)
            end_date = today
        elif date_filter == "custom" and custom_start and custom_end:
            start_date, end_date = custom_start, custom_end
        else: # this_month default
            start_date = date(today.year, today.month, 1)
            end_date = today

        # Purchase Orders (Payables)
        purchase_orders = Order.objects.filter(owner=user, order_type="PURCHASE")
        all_unpaid_orders = purchase_orders.filter(due_amount__gt=0)

        # 1. KPIs
        total_payables = quantize_money(all_unpaid_orders.aggregate(total=Sum("due_amount"))["total"])
        
        # Total Paid in period
        period_payments = SupplierPayment.objects.filter(
            supplier__owner=user,
            status="completed",
            payment_date__gte=start_date,
            payment_date__lte=end_date
        )
        total_paid_period = quantize_money(period_payments.aggregate(total=Sum("amount"))["total"])

        # All-time total paid
        all_payments = SupplierPayment.objects.filter(supplier__owner=user, status="completed")
        total_paid_all_time = quantize_money(all_payments.aggregate(total=Sum("amount"))["total"])

        # Overdue payables
        overdue_orders = all_unpaid_orders.filter(payment_due_date__lt=today)
        total_overdue = quantize_money(overdue_orders.aggregate(total=Sum("due_amount"))["total"])

        # Due in next 7 days
        due_7_days_orders = all_unpaid_orders.filter(payment_due_date__gte=today, payment_due_date__lte=today + timedelta(days=7))
        total_due_7_days = quantize_money(due_7_days_orders.aggregate(total=Sum("due_amount"))["total"])

        # Due in next 30 days
        due_30_days_orders = all_unpaid_orders.filter(payment_due_date__gte=today, payment_due_date__lte=today + timedelta(days=30))
        total_due_30_days = quantize_money(due_30_days_orders.aggregate(total=Sum("due_amount"))["total"])

        # Pending approvals (Maker-checker)
        pending_approvals = SupplierPayment.objects.filter(supplier__owner=user, status="pending_approval")
        pending_approval_count = pending_approvals.count()
        pending_approval_amount = quantize_money(pending_approvals.aggregate(total=Sum("amount"))["total"])

        # 2. Payment Mode Breakdown (for charts)
        mode_counts = period_payments.values("payment_mode").annotate(total_amount=Sum("amount")).order_by("-total_amount")
        mode_breakdown = {item["payment_mode"]: quantize_money(item["total_amount"]) for item in mode_counts}

        # 3. Aging Analysis (0-30 days, 31-60 days, 61-90 days, 90+ days)
        aging = {
            "0_30": Decimal("0.00"),
            "31_60": Decimal("0.00"),
            "61_90": Decimal("0.00"),
            "90_plus": Decimal("0.00"),
        }
        for o in all_unpaid_orders:
            due_d = o.payment_due_date or o.created_at.date()
            days_past = (today - due_d).days
            amt = quantize_money(o.due_amount)
            if days_past <= 30:
                aging["0_30"] += amt
            elif days_past <= 60:
                aging["31_60"] += amt
            elif days_past <= 90:
                aging["61_90"] += amt
            else:
                aging["90_plus"] += amt

        # 4. Top Suppliers by Outstanding Due
        supplier_dues = []
        suppliers = Party.objects.filter(owner=user, party_type="supplier", is_active=True)
        for sup in suppliers:
            sup_orders = all_unpaid_orders.filter(party=sup)
            sup_due = quantize_money(sup_orders.aggregate(total=Sum("due_amount"))["total"])
            if sup_due > Decimal("0.00") or sup.opening_balance > Decimal("0.00"):
                supplier_dues.append({
                    "id": sup.id,
                    "name": sup.name,
                    "mobile": sup.mobile or "",
                    "due_amount": sup_due + quantize_money(sup.opening_balance),
                    "upi_id": sup.upi_id or "",
                    "bank_name": sup.bank_name or "",
                    "account_number": sup.bank_account_number or "",
                    "ifsc": sup.ifsc_code or "",
                })
        supplier_dues.sort(key=lambda x: x["due_amount"], reverse=True)

        # 5. Upcoming Commitments
        upcoming_commitments = PaymentCommitment.objects.filter(
            owner=user,
            status="scheduled",
            commitment_date__gte=today
        ).select_related("supplier", "order").order_by("commitment_date")[:10]

        return {
            "kpis": {
                "total_payables": total_payables,
                "total_paid_period": total_paid_period,
                "total_paid_all_time": total_paid_all_time,
                "total_overdue": total_overdue,
                "total_due_7_days": total_due_7_days,
                "total_due_30_days": total_due_30_days,
                "pending_approval_count": pending_approval_count,
                "pending_approval_amount": pending_approval_amount,
            },
            "aging": aging,
            "mode_breakdown": mode_breakdown,
            "top_suppliers": supplier_dues[:10],
            "upcoming_commitments": upcoming_commitments,
            "date_filter": date_filter,
            "start_date": start_date,
            "end_date": end_date,
        }

    @staticmethod
    @transaction.atomic
    def process_single_payment(
        order: Order,
        amount: Decimal,
        payment_mode: str,
        reference: Optional[str] = None,
        utr_number: Optional[str] = None,
        bank_account=None,
        cheque_date: Optional[date] = None,
        cheque_clearing_status: str = "cleared",
        notes: Optional[str] = None,
        payment_date: Optional[date] = None,
        receipt_file=None,
        requires_approval: bool = False,
        created_by=None,
        batch_id: str = "",
        idempotency_key: Optional[str] = None,
    ) -> SupplierPayment:
        """
        Processes a full or partial payment against a single purchase order.
        Validates that amount <= due_amount.
        Updates order.due_amount and order.status upon completion.
        Uses select_for_update() locking to prevent concurrent double disbursement.
        """
        amount = quantize_money(amount)
        if amount <= Decimal("0.00"):
            raise ValueError("Payment amount must be greater than zero.")

        # Lock order row for update to ensure concurrency protection
        sqlite_acquire_write_lock(Order, {"id": order.id}, noop_update={"order_type": F("order_type")})
        locked_order = Order.objects.select_for_update().get(id=order.id)
        if idempotency_key:
            existing = SupplierPayment.objects.select_for_update().filter(idempotency_key=idempotency_key).first()
            if existing:
                return existing

        # Gate D: Payment Hold check — block payment if 3-Way Match has unresolved blocking discrepancy
        try:
            from procurement.models import ThreeWayMatch
            blocking_match = ThreeWayMatch.objects.filter(
                purchase_order=locked_order,
                status__in=[
                    "quantity_mismatch",  # ThreeWayMatch.MatchStatus.QUANTITY_MISMATCH
                    "price_mismatch",     # ThreeWayMatch.MatchStatus.PRICE_MISMATCH
                    "tax_mismatch",       # ThreeWayMatch.MatchStatus.TAX_MISMATCH
                    "over_invoiced",      # ThreeWayMatch.MatchStatus.OVER_INVOICED
                    "duplicate_invoice",  # ThreeWayMatch.MatchStatus.DUPLICATE_INVOICE
                ],
            ).first()
            if blocking_match:
                raise ValueError(
                    "Payment Hold: Is Purchase Order par 3-Way Match discrepancy pending hai. "
                    "Pehle Manager/Approver se discrepancy resolve ya approve karwayein, uske baad payment release hogi."
                )
        except ImportError:
            pass

        # Recalculate order due if needed
        order_due = quantize_money(locked_order.due_amount)
        if order_due == Decimal("0.00") and locked_order.status != "PAID":
            # Compute from total - completed payments
            total_amt = quantize_money(locked_order.total_amount())
            completed_paid = quantize_money(
                SupplierPayment.objects.filter(order=locked_order, status="completed").aggregate(t=Sum("amount"))["t"]
            )
            order_due = max(Decimal("0.00"), total_amt - completed_paid)
            locked_order.due_amount = order_due
            locked_order.save(update_fields=["due_amount"])

        if amount > order_due:
            raise ValueError(f"Payment amount (₹{amount}) cannot exceed current bill due amount (₹{order_due}).")

        if payment_date is None:
            payment_date = timezone.now().date()

        status = "pending_approval" if requires_approval else "completed"

        payment = SupplierPayment(
            supplier=locked_order.party,
            order=locked_order,
            amount=amount,
            payment_mode=payment_mode,
            reference=reference,
            utr_number=utr_number,
            bank_account=bank_account,
            cheque_date=cheque_date,
            cheque_clearing_status=cheque_clearing_status,
            receipt_file=receipt_file,
            status=status,
            batch_id=batch_id or str(uuid.uuid4())[:12],
            idempotency_key=idempotency_key,
            notes=notes,
            payment_date=payment_date,
        )
        payment._skip_gl_post_signal = True
        payment.save()

        if not requires_approval:
            AdvancedSupplierPaymentService._finalize_order_payment(locked_order, amount)
            if cheque_clearing_status == "cleared":
                from ledger.services.posting import post_supplier_payment
                post_supplier_payment(payment.id)

        return payment

    @staticmethod
    @transaction.atomic
    def mark_cheque_cleared(payment: SupplierPayment, user, notes: str = "") -> SupplierPayment:
        """
        Marks a pending or deposited cheque payment as CLEARED.
        - Validates payment_mode == 'cheque'
        - Prevents duplicate transition if already cleared
        - Transitions cheque_clearing_status to 'cleared'
        - Triggers GL posting (Dr Supplier / Cr Bank) via post_supplier_payment
        - Logs audit note with actor user and timestamp
        """
        if payment.payment_mode != "cheque":
            raise ValueError(f"Payment #{payment.id} is not a cheque payment (mode: '{payment.payment_mode}').")

        if payment.cheque_clearing_status == "cleared":
            raise ValueError(f"Cheque payment #{payment.id} is already cleared.")

        payment.cheque_clearing_status = "cleared"
        audit_stamp = f"[Cheque Cleared by {user.username} on {timezone.now().strftime('%Y-%m-%d %H:%M')}"
        if notes:
            audit_stamp += f": {notes}"
        audit_stamp += "]"
        payment.notes = f"{payment.notes or ''} {audit_stamp}".strip()
        payment.save(update_fields=["cheque_clearing_status", "notes"])

        # Trigger GL posting now that funds have cleared
        from ledger.services.posting import post_supplier_payment
        post_supplier_payment(payment.id)

        return payment

    @staticmethod
    @transaction.atomic
    def mark_cheque_bounced(payment: SupplierPayment, user, reason: str = "") -> SupplierPayment:
        """
        Marks an outgoing cheque payment as BOUNCED.
        - Validates payment_mode == 'cheque'
        - Prevents duplicate transition if already bounced
        - Restores order.due_amount on linked purchase order
        - Recalculates order status (PENDING or PARTIAL)
        - Transitions cheque_clearing_status to 'bounced'
        - If previously cleared, voids/reverses GL voucher via post_supplier_payment
        - Logs audit note with reason, actor user, and timestamp
        """
        if payment.payment_mode != "cheque":
            raise ValueError(f"Payment #{payment.id} is not a cheque payment (mode: '{payment.payment_mode}').")

        if payment.cheque_clearing_status == "bounced":
            raise ValueError(f"Cheque payment #{payment.id} is already marked as bounced.")

        if payment.order:
            locked_order = Order.objects.select_for_update().get(id=payment.order.id)
            # Restore due amount on purchase bill
            new_due = quantize_money(locked_order.due_amount) + quantize_money(payment.amount)
            locked_order.due_amount = new_due
            total_bill = quantize_money(locked_order.total_amount())
            if new_due >= total_bill:
                locked_order.status = "PENDING"
            else:
                locked_order.status = "PARTIAL"
            locked_order.save(update_fields=["due_amount", "status"])
        elif payment.is_advance:
            # Advance cheque bounced: zero out advance balance and mark cancelled
            payment.advance_balance = Decimal("0.00")
            payment.status = "cancelled"

        # Update cheque status and audit trail
        payment.cheque_clearing_status = "bounced"
        audit_stamp = f"[Cheque Bounced recorded by {user.username} on {timezone.now().strftime('%Y-%m-%d %H:%M')}"
        if reason:
            audit_stamp += f" - Reason: {reason}"
        audit_stamp += "]"
        payment.notes = f"{payment.notes or ''} {audit_stamp}".strip()
        update_fields = ["cheque_clearing_status", "notes"]
        if payment.is_advance:
            update_fields.extend(["advance_balance", "status"])
        payment.save(update_fields=update_fields)

        # Void or reverse GL voucher
        from ledger.services.posting import post_supplier_payment
        post_supplier_payment(payment.id)

        return payment

    @staticmethod
    def _finalize_order_payment(order: Order, amount: Decimal):
        """Atomically updates order due amount and status."""
        new_due = max(Decimal("0.00"), quantize_money(order.due_amount) - amount)
        order.due_amount = new_due
        if new_due == Decimal("0.00"):
            order.status = "PAID"
        else:
            order.status = "PARTIAL"
        order.save(update_fields=["due_amount", "status"])

    @staticmethod
    @transaction.atomic
    def reverse_supplier_payment(payment: SupplierPayment, user, reason: str = "") -> SupplierPayment:
        """
        Reverses an existing completed payment.
        Restores the bill's due amount and transitions the payment status to 'cancelled'.
        Triggers GL voiding via post_supplier_payment logic.
        """
        if payment.status != "completed":
            raise ValueError(f"Only completed payments can be reversed. Current status: '{payment.status}'.")

        locked_order = Order.objects.select_for_update().get(id=payment.order.id)
        
        # Restore due amount on bill
        new_due = quantize_money(locked_order.due_amount) + quantize_money(payment.amount)
        locked_order.due_amount = new_due
        total_bill = quantize_money(locked_order.total_amount())
        if new_due >= total_bill:
            locked_order.status = "PENDING"
        else:
            locked_order.status = "PARTIAL"
        locked_order.save(update_fields=["due_amount", "status"])

        # Mark payment as cancelled
        payment.status = "cancelled"
        payment.notes = (payment.notes or "") + f" [Reversed by {user.username}: {reason}]"
        payment.save(update_fields=["status", "notes"])

        # Trigger GL void
        from ledger.services.posting import post_supplier_payment
        post_supplier_payment(payment.id)

        return payment

    @staticmethod
    @transaction.atomic
    def process_split_payment(
        order: Order,
        splits: List[Dict[str, Any]],
        notes: Optional[str] = None,
        payment_date: Optional[date] = None,
        requires_approval: bool = False,
    ) -> List[SupplierPayment]:
        """
        Supports paying a single bill across multiple payment modes
        e.g., Cash ₹5,000 + UPI ₹10,000 + Bank Transfer ₹15,000.
        All splits share a common batch_id.
        """
        if not splits:
            raise ValueError("At least one payment split is required.")

        total_requested = sum((quantize_money(s.get("amount", 0)) for s in splits), Decimal("0.00"))
        order_due = quantize_money(order.due_amount)
        if total_requested > order_due:
            raise ValueError(f"Total split payments (₹{total_requested}) exceed bill due amount (₹{order_due}).")

        batch_id = f"SPLIT-{uuid.uuid4().hex[:10].upper()}"
        created_payments = []

        for split in splits:
            s_amt = quantize_money(split.get("amount", 0))
            if s_amt <= Decimal("0.00"):
                continue
            p = AdvancedSupplierPaymentService.process_single_payment(
                order=order,
                amount=s_amt,
                payment_mode=split.get("payment_mode", "cash"),
                reference=split.get("reference"),
                utr_number=split.get("utr_number"),
                bank_account=split.get("bank_account"),
                cheque_date=split.get("cheque_date"),
                cheque_clearing_status=split.get("cheque_clearing_status", "cleared"),
                notes=notes or split.get("notes"),
                payment_date=payment_date,
                requires_approval=requires_approval,
                batch_id=batch_id,
            )
            created_payments.append(p)

        return created_payments

    @staticmethod
    @transaction.atomic
    def process_multiple_bill_allocation(
        supplier: Party,
        allocations: List[Dict[str, Any]],  # [{'order_id': 12, 'amount': 15000}, ...]
        payment_mode: str,
        reference: Optional[str] = None,
        utr_number: Optional[str] = None,
        bank_account=None,
        payment_date: Optional[date] = None,
        notes: Optional[str] = None,
        requires_approval: bool = False,
    ) -> List[SupplierPayment]:
        """
        Allocates a lump-sum supplier disbursement across multiple selected purchase bills.
        Each allocation creates its own SupplierPayment linked by a common batch_id.
        """
        if not allocations:
            raise ValueError("No bill allocations provided.")

        batch_id = f"MULTI-{uuid.uuid4().hex[:10].upper()}"
        created_payments = []

        for alloc in allocations:
            order_id = alloc.get("order_id")
            amt = quantize_money(alloc.get("amount", 0))
            if amt <= Decimal("0.00"):
                continue

            order = Order.objects.select_for_update().get(id=order_id, party=supplier, order_type="PURCHASE")
            p = AdvancedSupplierPaymentService.process_single_payment(
                order=order,
                amount=amt,
                payment_mode=payment_mode,
                reference=reference,
                utr_number=utr_number,
                bank_account=bank_account,
                notes=notes,
                payment_date=payment_date,
                requires_approval=requires_approval,
                batch_id=batch_id,
            )
            created_payments.append(p)

        return created_payments

    @staticmethod
    def approve_supplier_payment(payment: SupplierPayment, checker_user) -> SupplierPayment:
        """Maker-checker approval: Checker verifies and posts the payment."""
        def _do():
            with transaction.atomic():
                sqlite_acquire_write_lock(SupplierPayment, {"id": payment.id}, noop_update={"status": F("status")})
                locked_payment = SupplierPayment.objects.select_for_update().select_related("order").get(id=payment.id)
                if locked_payment.status != "pending_approval":
                    raise ValueError(f"Cannot approve payment with status '{locked_payment.status}'.")

                locked_payment.status = "completed"
                locked_payment.approved_by = checker_user
                locked_payment.approved_at = timezone.now()
                locked_payment._skip_gl_post_signal = True
                locked_payment.save(update_fields=["status", "approved_by", "approved_at"])

                if locked_payment.order_id:
                    sqlite_acquire_write_lock(Order, {"id": locked_payment.order_id}, noop_update={"order_type": F("order_type")})
                    locked_order = Order.objects.select_for_update().get(id=locked_payment.order_id)
                    AdvancedSupplierPaymentService._finalize_order_payment(locked_order, locked_payment.amount)

                if locked_payment.cheque_clearing_status == "cleared":
                    from ledger.services.posting import post_supplier_payment
                    post_supplier_payment(locked_payment.id)
                return locked_payment

        return run_with_sqlite_lock_retry(_do)

    @staticmethod
    @transaction.atomic
    def mark_cheque_cleared(payment: SupplierPayment, user, notes: str = "") -> SupplierPayment:
        """
        Marks a pending or deposited cheque payment as CLEARED.
        - Validates payment_mode == 'cheque'
        - Prevents duplicate transition if already cleared
        - Transitions cheque_clearing_status to 'cleared'
        - Triggers GL posting (Dr Supplier / Cr Bank) via post_supplier_payment
        - Logs audit note with actor user and timestamp
        """
        if payment.payment_mode != "cheque":
            raise ValueError(f"Payment #{payment.id} is not a cheque payment (mode: '{payment.payment_mode}').")

        if payment.cheque_clearing_status == "cleared":
            raise ValueError(f"Cheque payment #{payment.id} is already cleared.")

        payment.cheque_clearing_status = "cleared"
        audit_stamp = f"[Cheque Cleared by {user.username} on {timezone.now().strftime('%Y-%m-%d %H:%M')}"
        if notes:
            audit_stamp += f": {notes}"
        audit_stamp += "]"
        payment.notes = f"{payment.notes or ''} {audit_stamp}".strip()
        payment.save(update_fields=["cheque_clearing_status", "notes"])

        # Trigger GL posting now that funds have cleared
        from ledger.services.posting import post_supplier_payment
        post_supplier_payment(payment.id)

        return payment

    @staticmethod
    @transaction.atomic
    def mark_cheque_bounced(payment: SupplierPayment, user, reason: str = "") -> SupplierPayment:
        """
        Marks an outgoing cheque payment as BOUNCED.
        - Validates payment_mode == 'cheque'
        - Prevents duplicate transition if already bounced
        - Restores order.due_amount on linked purchase order
        - Recalculates order status (PENDING or PARTIAL)
        - Transitions cheque_clearing_status to 'bounced'
        - If previously cleared, voids/reverses GL voucher via post_supplier_payment
        - Logs audit note with reason, actor user, and timestamp
        """
        if payment.payment_mode != "cheque":
            raise ValueError(f"Payment #{payment.id} is not a cheque payment (mode: '{payment.payment_mode}').")

        if payment.cheque_clearing_status == "bounced":
            raise ValueError(f"Cheque payment #{payment.id} is already marked as bounced.")

        if payment.order:
            locked_order = Order.objects.select_for_update().get(id=payment.order.id)
            # Restore due amount on purchase bill
            new_due = quantize_money(locked_order.due_amount) + quantize_money(payment.amount)
            locked_order.due_amount = new_due
            total_bill = quantize_money(locked_order.total_amount())
            if new_due >= total_bill:
                locked_order.status = "PENDING"
            else:
                locked_order.status = "PARTIAL"
            locked_order.save(update_fields=["due_amount", "status"])
        elif payment.is_advance:
            # Advance cheque bounced: zero out advance balance and mark cancelled
            payment.advance_balance = Decimal("0.00")
            payment.status = "cancelled"

        # Update cheque status and audit trail
        payment.cheque_clearing_status = "bounced"
        audit_stamp = f"[Cheque Bounced recorded by {user.username} on {timezone.now().strftime('%Y-%m-%d %H:%M')}"
        if reason:
            audit_stamp += f" - Reason: {reason}"
        audit_stamp += "]"
        payment.notes = f"{payment.notes or ''} {audit_stamp}".strip()
        update_fields = ["cheque_clearing_status", "notes"]
        if payment.is_advance:
            update_fields.extend(["advance_balance", "status"])
        payment.save(update_fields=update_fields)

        # Void or reverse GL voucher
        from ledger.services.posting import post_supplier_payment
        post_supplier_payment(payment.id)

        return payment

    @staticmethod
    def reject_supplier_payment(payment: SupplierPayment, checker_user, reason: str = "") -> SupplierPayment:
        """Maker-checker rejection."""
        def _do():
            with transaction.atomic():
                sqlite_acquire_write_lock(SupplierPayment, {"id": payment.id}, noop_update={"status": F("status")})
                locked_payment = SupplierPayment.objects.select_for_update().get(id=payment.id)
                if locked_payment.status != "pending_approval":
                    raise ValueError(f"Cannot reject payment with status '{locked_payment.status}'.")

                locked_payment.status = "rejected"
                locked_payment.notes = (locked_payment.notes or "") + f" [Rejected by {checker_user.username}: {reason}]"
                locked_payment._skip_gl_post_signal = True
                locked_payment.save(update_fields=["status", "notes"])
                return locked_payment

        return run_with_sqlite_lock_retry(_do)

    @staticmethod
    def mark_cheque_cleared(payment: SupplierPayment, user, notes: str = "") -> SupplierPayment:
        """
        Marks a pending or deposited cheque payment as CLEARED.
        - Validates payment_mode == 'cheque'
        - Prevents duplicate transition if already cleared
        - Transitions cheque_clearing_status to 'cleared'
        - Triggers GL posting (Dr Supplier / Cr Bank) via post_supplier_payment
        - Logs audit note with actor user and timestamp
        """
        def _do():
            with transaction.atomic():
                sqlite_acquire_write_lock(SupplierPayment, {"id": payment.id}, noop_update={"status": F("status")})
                locked_payment = SupplierPayment.objects.select_for_update().get(id=payment.id)
                if locked_payment.payment_mode != "cheque":
                    raise ValueError(f"Payment #{locked_payment.id} is not a cheque payment (mode: '{locked_payment.payment_mode}').")

                if locked_payment.cheque_clearing_status == "cleared":
                    raise ValueError(f"Cheque payment #{locked_payment.id} is already cleared.")

                locked_payment.cheque_clearing_status = "cleared"
                audit_stamp = f"[Cheque Cleared by {user.username} on {timezone.now().strftime('%Y-%m-%d %H:%M')}"
                if notes:
                    audit_stamp += f": {notes}"
                audit_stamp += "]"
                locked_payment.notes = f"{locked_payment.notes or ''} {audit_stamp}".strip()
                locked_payment._skip_gl_post_signal = True
                locked_payment.save(update_fields=["cheque_clearing_status", "notes"])

                # Trigger GL posting now that funds have cleared
                from ledger.services.posting import post_supplier_payment
                post_supplier_payment(locked_payment.id)

                return locked_payment

        return run_with_sqlite_lock_retry(_do)

    @staticmethod
    @transaction.atomic
    def mark_cheque_bounced(payment: SupplierPayment, user, reason: str = "") -> SupplierPayment:
        """
        Marks an outgoing cheque payment as BOUNCED.
        - Validates payment_mode == 'cheque'
        - Prevents duplicate transition if already bounced
        - Restores order.due_amount on linked purchase order
        - Recalculates order status (PENDING or PARTIAL)
        - Transitions cheque_clearing_status to 'bounced'
        - If previously cleared, voids/reverses GL voucher via post_supplier_payment
        - Logs audit note with reason, actor user, and timestamp
        """
        if payment.payment_mode != "cheque":
            raise ValueError(f"Payment #{payment.id} is not a cheque payment (mode: '{payment.payment_mode}').")

        if payment.cheque_clearing_status == "bounced":
            raise ValueError(f"Cheque payment #{payment.id} is already marked as bounced.")

        if payment.order:
            locked_order = Order.objects.select_for_update().get(id=payment.order.id)
            # Restore due amount on purchase bill
            new_due = quantize_money(locked_order.due_amount) + quantize_money(payment.amount)
            locked_order.due_amount = new_due
            total_bill = quantize_money(locked_order.total_amount())
            if new_due >= total_bill:
                locked_order.status = "PENDING"
            else:
                locked_order.status = "PARTIAL"
            locked_order.save(update_fields=["due_amount", "status"])
        elif payment.is_advance:
            # Advance cheque bounced: zero out advance balance and mark cancelled
            payment.advance_balance = Decimal("0.00")
            payment.status = "cancelled"

        # Update cheque status and audit trail
        payment.cheque_clearing_status = "bounced"
        audit_stamp = f"[Cheque Bounced recorded by {user.username} on {timezone.now().strftime('%Y-%m-%d %H:%M')}"
        if reason:
            audit_stamp += f" - Reason: {reason}"
        audit_stamp += "]"
        payment.notes = f"{payment.notes or ''} {audit_stamp}".strip()
        update_fields = ["cheque_clearing_status", "notes"]
        if payment.is_advance:
            update_fields.extend(["advance_balance", "status"])
        payment.save(update_fields=update_fields)

        # Void or reverse GL voucher
        from ledger.services.posting import post_supplier_payment
        post_supplier_payment(payment.id)

        return payment

    @staticmethod
    def get_supplier_outstanding_statement(supplier: Party, start_date: Optional[date] = None, end_date: Optional[date] = None) -> Dict[str, Any]:
        """
        Generates an audit-ready running balance statement for a supplier.
        Reconciles Purchases, Payments, Opening Balances, and Net Payable.
        """
        entries = []
        op_bal = quantize_money(supplier.opening_balance)
        running_bal = op_bal

        if op_bal != Decimal("0.00"):
            entries.append({
                "date": supplier.created_at.date(),
                "type": "OPENING_BALANCE",
                "reference": "Opening Balance",
                "debit": Decimal("0.00"),
                "credit": op_bal,
                "running_balance": running_bal,
            })

        purchases = Order.objects.filter(party=supplier, order_type="PURCHASE").order_by("created_at")
        payments = SupplierPayment.objects.filter(supplier=supplier, status="completed").order_by("payment_date")

        combined = []
        for p in purchases:
            combined.append({
                "date": p.created_at.date(),
                "created_at": p.created_at,
                "type": "PURCHASE_BILL",
                "reference": f"PO #{p.id} / Inv: {p.invoice_number or 'N/A'}",
                "amount": quantize_money(p.total_amount()),
                "is_credit": True,  # Increases liability to supplier
                "obj": p,
            })
        for pay in payments:
            combined.append({
                "date": pay.payment_date,
                "created_at": pay.created_at,
                "type": "PAYMENT",
                "reference": f"Pay #{pay.id} ({pay.get_payment_mode_display()}) Ref: {pay.reference or pay.utr_number or 'N/A'}",
                "amount": quantize_money(pay.amount),
                "is_credit": False,  # Decreases liability to supplier
                "obj": pay,
            })

        combined.sort(key=lambda x: (x["date"], x["created_at"]))

        for item in combined:
            if item["is_credit"]:
                credit = item["amount"]
                debit = Decimal("0.00")
                running_bal += credit
            else:
                credit = Decimal("0.00")
                debit = item["amount"]
                running_bal -= debit

            entries.append({
                "date": item["date"],
                "type": item["type"],
                "reference": item["reference"],
                "debit": debit,
                "credit": credit,
                "running_balance": running_bal,
            })

        # Apply date filters if supplied
        if start_date:
            entries = [e for e in entries if e["date"] >= start_date]
        if end_date:
            entries = [e for e in entries if e["date"] <= end_date]

        return {
            "supplier": supplier,
            "opening_balance": op_bal,
            "closing_balance": running_bal,
            "entries": entries,
            "total_bills": sum((e["credit"] for e in entries), Decimal("0.00")),
            "total_disbursed": sum((e["debit"] for e in entries), Decimal("0.00")),
        }

    @staticmethod
    def dispatch_due_payment_reminders(
        user,
        target_date: Optional[date] = None,
        force: bool = False,
        retry_failed: bool = True,
        channels: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        """
        Scans all upcoming and overdue purchase orders for the user and logs/sends notifications.
        - Calculates live outstanding balance (due_amount > 0).
        - Categorizes: 'overdue' (< today), 'due_date' (== today), 'before_due' (due within 3 days).
        - Idempotent: Prevents duplicate reminder logs on the same day unless force=True.
        - Safe Retry: Automatically retries logs with status='failed' when retry_failed=True.
        - Integrates with central NotificationService (in_app, email, sms, whatsapp).
        - Strictly read-only on orders, balances, and ledger (NO balance changes, NO vouchers).
        """
        today = target_date or timezone.now().date()
        unpaid = Order.objects.filter(
            owner=user,
            order_type="PURCHASE",
            due_amount__gt=0,
            payment_due_date__isnull=False
        ).select_related("party")

        notif_channels = channels or ["in_app"]
        notif_service = NotificationService()
        sent_count = 0
        skipped_count = 0
        failed_count = 0
        retried_count = 0
        details = []

        for po in unpaid:
            due_d = po.payment_due_date
            if due_d < today:
                rem_type = "overdue"
                days_over = (today - due_d).days
                title = f"⚠️ Overdue Supplier Bill: {po.party.name}"
                msg = f"Purchase Order #{po.id} for {po.party.name} is OVERDUE by {days_over} day{'s' if days_over > 1 else ''}. Outstanding: ₹{po.due_amount}."
            elif due_d == today:
                rem_type = "due_date"
                title = f"🔔 Supplier Bill Due Today: {po.party.name}"
                msg = f"Purchase Order #{po.id} for {po.party.name} is DUE TODAY. Amount: ₹{po.due_amount}."
            elif due_d <= today + timedelta(days=3):
                rem_type = "before_due"
                days_left = (due_d - today).days
                title = f"📅 Upcoming Supplier Bill: {po.party.name}"
                msg = f"Purchase Order #{po.id} for {po.party.name} is due in {days_left} day{'s' if days_left > 1 else ''} ({due_d}). Amount: ₹{po.due_amount}."
            else:
                continue

            # Check existing logs for today
            today_logs = SupplierPaymentReminderLog.objects.filter(
                owner=user,
                order=po,
                reminder_type=rem_type,
                sent_at__date=today
            )
            already_sent = today_logs.filter(status="sent").exists()
            failed_log = today_logs.filter(status="failed").first() if retry_failed else None

            if already_sent and not force:
                skipped_count += 1
                continue

            # Idempotency dedupe key for NotificationService
            dedupe_key = f"supp_reminder_{po.id}_{rem_type}_{today.isoformat()}"
            action_url = f"/app/suppliers/bills/{po.id}/"

            delivery_success = True
            delivery_err = ""
            for ch in notif_channels:
                try:
                    notif_service.send(
                        recipient=user,
                        title=title,
                        message=msg,
                        type="reminder",
                        priority="high" if rem_type == "overdue" else "medium",
                        source="supplier_payment_reminder_engine",
                        entity_type="commerce.Order",
                        entity_id=str(po.id),
                        action_url=action_url,
                        dedupe_key=f"{dedupe_key}_{ch}",
                        channels=[ch],
                    )
                except Exception as exc:
                    delivery_success = False
                    delivery_err = str(exc)

            if delivery_success:
                if failed_log:
                    failed_log.status = "sent"
                    failed_log.save(update_fields=["status"])
                    retried_count += 1
                else:
                    SupplierPaymentReminderLog.objects.create(
                        owner=user,
                        supplier=po.party,
                        order=po,
                        reminder_type=rem_type,
                        channel=notif_channels[0] if notif_channels else "in_app",
                        status="sent"
                    )
                sent_count += 1
                details.append({
                    "po_id": po.id,
                    "supplier": po.party.name,
                    "type": rem_type,
                    "amount": str(po.due_amount),
                    "status": "sent"
                })
            else:
                failed_count += 1
                if not failed_log:
                    SupplierPaymentReminderLog.objects.create(
                        owner=user,
                        supplier=po.party,
                        order=po,
                        reminder_type=rem_type,
                        channel=notif_channels[0] if notif_channels else "in_app",
                        status="failed"
                    )
                details.append({
                    "po_id": po.id,
                    "supplier": po.party.name,
                    "type": rem_type,
                    "amount": str(po.due_amount),
                    "status": "failed",
                    "error": delivery_err
                })

        class ReminderResult(dict):
            """Dictionary subclass that supports integer comparison for backward compatibility."""
            def __int__(self):
                return self.get("sent", 0)
            def __ge__(self, other):
                val = int(other) if isinstance(other, (int, float, Decimal)) else other
                return self.get("sent", 0) >= val
            def __gt__(self, other):
                val = int(other) if isinstance(other, (int, float, Decimal)) else other
                return self.get("sent", 0) > val
            def __le__(self, other):
                val = int(other) if isinstance(other, (int, float, Decimal)) else other
                return self.get("sent", 0) <= val
            def __lt__(self, other):
                val = int(other) if isinstance(other, (int, float, Decimal)) else other
                return self.get("sent", 0) < val
            def __eq__(self, other):
                if isinstance(other, (int, float, Decimal)):
                    return self.get("sent", 0) == int(other)
                return super().__eq__(other)

        return ReminderResult({
            "processed": len(unpaid),
            "sent": sent_count,
            "skipped": skipped_count,
            "failed": failed_count,
            "retried": retried_count,
            "details": details,
        })

    # =========================================================================
    # SUPPLIER ADVANCE MANAGEMENT (PHASE B1-B & B1-B2 HARDENING)
    # =========================================================================

    @staticmethod
    @transaction.atomic
    def create_supplier_advance(
        supplier: Party,
        amount: Decimal,
        payment_mode: str,
        user=None,
        reference: Optional[str] = None,
        utr_number: Optional[str] = None,
        bank_account=None,
        payment_date: Optional[date] = None,
        notes: Optional[str] = None,
        cheque_date: Optional[date] = None,
        cheque_clearing_status: str = "pending",
        receipt_file=None,
        requires_approval: bool = False,
        idempotency_key: Optional[str] = None,
    ) -> SupplierPayment:
        """
        Creates an unadjusted supplier advance disbursement.
        - `is_advance = True`, `order = None`
        - Initial `advance_balance = amount`
        - Idempotency: Checks for duplicate idempotency_key for same tenant.
        """
        amount = quantize_money(amount)
        if amount <= Decimal("0.00"):
            raise ValueError(f"Advance amount must be greater than zero. Received: {amount}")

        if payment_mode not in dict(SupplierPayment.PAYMENT_MODES):
            raise ValueError(f"Invalid payment mode: '{payment_mode}'.")

        # Determine tenant owner
        owner = user or getattr(supplier, "owner", None)
        if not owner:
            raise ValueError("Supplier must have a valid owner/tenant.")

        # Idempotency check
        if idempotency_key:
            existing = SupplierPayment.objects.filter(
                supplier__owner=owner,
                idempotency_key=idempotency_key,
            ).first()
            if existing:
                # Validate payload match
                if existing.amount != amount or existing.supplier_id != supplier.id:
                    raise ValueError(f"Idempotency key '{idempotency_key}' already used with different payload.")
                return existing

        if payment_date is None:
            payment_date = timezone.now().date()

        # Set default cheque clearing status
        if payment_mode == "cheque":
            if not cheque_clearing_status:
                cheque_clearing_status = "pending"
        else:
            cheque_clearing_status = "cleared"

        status = "pending_approval" if requires_approval else "completed"

        advance = SupplierPayment(
            supplier=supplier,
            order=None,
            amount=amount,
            is_advance=True,
            advance_balance=amount,
            payment_mode=payment_mode,
            reference=reference,
            utr_number=utr_number,
            bank_account=bank_account,
            cheque_date=cheque_date,
            cheque_clearing_status=cheque_clearing_status,
            receipt_file=receipt_file,
            status=status,
            batch_id=f"ADV-{uuid.uuid4().hex[:10].upper()}",
            idempotency_key=idempotency_key,
            notes=notes,
            payment_date=payment_date,
        )
        advance._skip_gl_post_signal = True
        advance.save()

        # Trigger immediate GL posting only if completed and cleared
        if status == "completed" and cheque_clearing_status == "cleared":
            from ledger.services.posting import post_supplier_payment
            post_supplier_payment(advance.id)

        return advance

    @staticmethod
    @transaction.atomic
    def adjust_supplier_advance(
        advance: SupplierPayment,
        order: Order,
        amount: Decimal,
        user,
        notes: str = "",
        idempotency_key: Optional[str] = None,
    ) -> SupplierAdvanceAdjustment:
        """
        Atomically knocks off / adjusts an existing supplier advance against an unpaid purchase order.
        - Enforces select_for_update() row-locking on both advance and order.
        - Idempotency: Checks for duplicate idempotency_key for same tenant.
        """
        amount = quantize_money(amount)
        if amount <= Decimal("0.00"):
            raise ValueError(f"Adjustment amount must be greater than zero. Received: {amount}")

        # Idempotency check
        if idempotency_key:
            existing = SupplierAdvanceAdjustment.objects.filter(
                owner=user,
                idempotency_key=idempotency_key,
            ).first()
            if existing:
                if existing.adjusted_amount != amount or existing.advance_payment_id != advance.id or existing.order_id != order.id:
                    raise ValueError(f"Idempotency key '{idempotency_key}' already used with different payload.")
                return existing

        # Acquire database locks in consistent order
        locked_advance = SupplierPayment.objects.select_for_update().get(id=advance.id)
        locked_order = Order.objects.select_for_update().get(id=order.id)

        # Tenant isolation
        adv_owner_id = getattr(locked_advance.supplier, "owner_id", None)
        order_owner_id = getattr(locked_order, "owner_id", None)
        user_id = getattr(user, "id", user)

        if adv_owner_id != user_id:
            raise PermissionError(f"Cross-tenant violation: Advance #{locked_advance.id} does not belong to user {user_id}.")
        if order_owner_id != user_id:
            raise PermissionError(f"Cross-tenant violation: Order #{locked_order.id} does not belong to user {user_id}.")

        # Supplier identity validation
        if locked_advance.supplier_id != locked_order.party_id:
            raise ValueError(
                f"Cross-supplier violation: Advance supplier ({locked_advance.supplier.name}) does not match order supplier ({locked_order.party.name})."
            )

        # Advance status & cheque validation
        if not locked_advance.is_advance:
            raise ValueError(f"Payment #{locked_advance.id} is not an advance payment.")

        if locked_advance.status != "completed":
            raise ValueError(f"Cannot adjust advance in '{locked_advance.status}' status. Only 'completed' advances can be adjusted.")

        if locked_advance.payment_mode == "cheque" and locked_advance.cheque_clearing_status != "cleared":
            raise ValueError(
                f"Cannot adjust cheque advance #{locked_advance.id} while clearing status is '{locked_advance.cheque_clearing_status}'. Cheque must be cleared first."
            )

        # Balance validations
        curr_adv_balance = quantize_money(locked_advance.advance_balance)
        if amount > curr_adv_balance:
            raise ValueError(f"Adjustment amount (₹{amount}) exceeds available advance balance (₹{curr_adv_balance}).")

        curr_due = quantize_money(locked_order.due_amount)
        if amount > curr_due:
            raise ValueError(f"Adjustment amount (₹{amount}) exceeds purchase order due amount (₹{curr_due}).")

        # Atomic deduction
        locked_advance.advance_balance = curr_adv_balance - amount
        locked_advance.save(update_fields=["advance_balance"])

        new_due = curr_due - amount
        locked_order.due_amount = new_due
        if new_due == Decimal("0.00"):
            locked_order.status = "PAID"
        else:
            locked_order.status = "PARTIAL"
        locked_order.save(update_fields=["due_amount", "status"])

        # Create Adjustment record
        adjustment = SupplierAdvanceAdjustment.objects.create(
            owner=user,
            advance_payment=locked_advance,
            order=locked_order,
            adjusted_amount=amount,
            adjusted_date=timezone.now().date(),
            status="active",
            idempotency_key=idempotency_key,
            notes=notes or f"Adjusted against PO #{locked_order.id}",
        )

        return adjustment

    @staticmethod
    @transaction.atomic
    def reverse_advance_adjustment(
        adjustment: SupplierAdvanceAdjustment,
        user,
        reason: str = "",
    ) -> SupplierAdvanceAdjustment:
        """
        Safely reverses an existing advance knock-off / adjustment:
        - Validates tenant ownership.
        - Validates adjustment is currently active (prevents double reversal).
        - Locks advance, order, and adjustment in consistent order.
        - Restores advance.advance_balance.
        - Validates bill state before restoring order.due_amount (checks if order is still active/valid).
        - Restores order.due_amount and recalculates order status (PARTIAL or PENDING).
        - Marks adjustment as 'reversed' with timestamp, actor, and reason.
        - Preserves the adjustment record permanently.
        """
        # Lock adjustment row
        locked_adj = SupplierAdvanceAdjustment.objects.select_for_update().get(id=adjustment.id)

        # Tenant isolation
        if locked_adj.owner != user:
            raise PermissionError(f"Cross-tenant violation: Adjustment #{locked_adj.id} does not belong to user {user}.")

        if locked_adj.status == "reversed":
            raise ValueError(f"Adjustment #{locked_adj.id} is already reversed.")

        # Lock advance and order in consistent order (advance then order)
        locked_advance = SupplierPayment.objects.select_for_update().get(id=locked_adj.advance_payment_id)
        locked_order = Order.objects.select_for_update().get(id=locked_adj.order_id)

        # Cross-tenant and cross-supplier checks
        adv_owner = getattr(locked_advance.supplier, "owner", None)
        order_owner = getattr(locked_order, "owner", None)
        if adv_owner != user or order_owner != user:
            raise PermissionError("Cross-tenant violation on linked advance or purchase order.")

        if locked_advance.supplier_id != locked_order.party_id:
            raise ValueError("Cross-supplier violation on linked advance and purchase order.")

        if locked_advance.status == "cancelled":
            raise ValueError(f"Cannot reverse adjustment: parent advance #{locked_advance.id} is cancelled.")

        # Safe bill state validation: if order was cancelled or returned, reject blind due restoration
        if locked_order.status in ["CANCELLED", "VOID", "RETURNED"]:
            raise ValueError(
                f"Cannot reverse adjustment against purchase order #{locked_order.id} with status '{locked_order.status}' without manual intervention."
            )

        amt = quantize_money(locked_adj.adjusted_amount)

        # Restore advance balance
        locked_advance.advance_balance = quantize_money(locked_advance.advance_balance) + amt
        locked_advance.save(update_fields=["advance_balance"])

        # Restore order due amount
        new_due = quantize_money(locked_order.due_amount) + amt
        locked_order.due_amount = new_due
        total_bill = quantize_money(locked_order.total_amount())
        if new_due >= total_bill:
            locked_order.status = "PENDING"
        else:
            locked_order.status = "PARTIAL"
        locked_order.save(update_fields=["due_amount", "status"])

        # Mark adjustment reversed
        locked_adj.status = "reversed"
        locked_adj.reversed_at = timezone.now()
        locked_adj.reversed_by = user
        locked_adj.reversal_reason = reason or "Adjustment reversed by user"
        audit_note = f"[Reversed by {user.username} on {timezone.now().strftime('%Y-%m-%d %H:%M')}: {reason}]"
        locked_adj.notes = f"{locked_adj.notes or ''} {audit_note}".strip()
        locked_adj.save(update_fields=["status", "reversed_at", "reversed_by", "reversal_reason", "notes", "updated_at"])

        return locked_adj

    @staticmethod
    @transaction.atomic
    def record_advance_refund(
        advance: SupplierPayment,
        amount: Decimal,
        refund_mode: str,
        user,
        reference: str = "",
        utr_number: str = "",
        bank_account=None,
        refund_date: Optional[date] = None,
        notes: str = "",
        idempotency_key: Optional[str] = None,
    ) -> SupplierAdvanceRefund:
        """
        Records a cash or bank refund of unadjusted advance money returned by the supplier.
        - Checks idempotency token.
        - Deducts advance.advance_balance atomically.
        - Posts GL Receipt voucher (Dr Bank/Cash / Cr Supplier Party).
        - Creates a permanent SupplierAdvanceRefund record linked to advance and GL voucher.
        """
        amount = quantize_money(amount)
        if amount <= Decimal("0.00"):
            raise ValueError(f"Refund amount must be greater than zero. Received: {amount}")

        # Idempotency check
        if idempotency_key:
            existing = SupplierAdvanceRefund.objects.filter(
                owner=user,
                idempotency_key=idempotency_key,
            ).first()
            if existing:
                if existing.amount != amount or existing.advance_payment_id != advance.id:
                    raise ValueError(f"Idempotency key '{idempotency_key}' already used with different payload.")
                return existing

        locked_advance = SupplierPayment.objects.select_for_update().get(id=advance.id)

        # Tenant isolation
        adv_owner = getattr(locked_advance.supplier, "owner", None)
        if adv_owner != user:
            raise PermissionError(f"Cross-tenant violation: Advance #{locked_advance.id} does not belong to user {user}.")

        if not locked_advance.is_advance:
            raise ValueError(f"Payment #{locked_advance.id} is not an advance payment.")

        if locked_advance.status != "completed":
            raise ValueError(f"Cannot refund advance with status '{locked_advance.status}'.")

        if locked_advance.payment_mode == "cheque" and locked_advance.cheque_clearing_status != "cleared":
            raise ValueError(f"Cannot refund cheque advance #{locked_advance.id} that is not cleared.")

        curr_balance = quantize_money(locked_advance.advance_balance)
        if amount > curr_balance:
            raise ValueError(f"Refund amount (₹{amount}) exceeds available advance balance (₹{curr_balance}).")

        # Deduct advance balance
        locked_advance.advance_balance = curr_balance - amount
        locked_advance.save(update_fields=["advance_balance"])

        # Post GL Receipt Voucher (Dr Bank/Cash / Cr Supplier Party)
        from ledger.models import LedgerAccount, LedgerTransaction
        from ledger.services.posting import (
            GLLine,
            get_or_create_party_account,
            get_or_create_system_account,
            sync_gl_transaction,
        )

        if refund_date is None:
            refund_date = timezone.now().date()

        if bank_account and getattr(bank_account, "ledger_account", None):
            cash_ac = bank_account.ledger_account
        else:
            cash_or_bank = "CASH" if refund_mode.lower() == "cash" else "BANK"
            cash_ac = get_or_create_system_account(user, cash_or_bank)

        party_ac = get_or_create_party_account(user, locked_advance.supplier)

        refund_narration = notes or f"Refund of unadjusted advance #{locked_advance.id} from {locked_advance.supplier.name}"
        if utr_number:
            refund_narration += f" (UTR: {utr_number})"

        lines = [
            GLLine(account=cash_ac, debit=amount, credit=Decimal("0.00"), description=f"Refund Receipt ({refund_mode.upper()})"),
            GLLine(account=party_ac, debit=Decimal("0.00"), credit=amount, party_id=locked_advance.supplier.id, description=f"{locked_advance.supplier.name}"),
        ]

        # Create structured permanent refund record first so its PK is unique for GL reference_id
        refund_record = SupplierAdvanceRefund.objects.create(
            owner=user,
            advance_payment=locked_advance,
            amount=amount,
            refund_date=refund_date,
            refund_mode=refund_mode,
            bank_account=bank_account,
            reference=reference,
            utr_number=utr_number,
            gl_voucher=None,
            status="completed",
            idempotency_key=idempotency_key,
            notes=notes,
        )

        refund_ref = f"ADV-REFUND-{refund_record.id}"

        txn = sync_gl_transaction(
            owner=user,
            voucher_type=LedgerTransaction.VoucherType.RECEIPT,
            reference_type="khataapp.SupplierPaymentRefund",
            reference_id=refund_record.id,
            reference_no=refund_ref,
            date=refund_date,
            narration=refund_narration,
            lines=lines,
        )
        refund_record.gl_voucher = txn
        refund_record.save(update_fields=["gl_voucher"])

        audit_stamp = f"[Refund #{refund_record.id} of ₹{amount} via {refund_mode} on {timezone.now().strftime('%Y-%m-%d %H:%M')}: {notes}]"
        locked_advance.notes = f"{locked_advance.notes or ''} {audit_stamp}".strip()
        locked_advance.save(update_fields=["notes"])

        return refund_record

    @staticmethod
    @transaction.atomic
    def reverse_supplier_advance(advance: SupplierPayment, user, reason: str = "") -> SupplierPayment:
        """
        Reverses an unadjusted supplier advance payment.
        - STRICT RULE: An advance cannot be reversed if it has any active adjustments or knock-offs.
        - Child adjustments must be reversed first before reversing the advance.
        - Transitions status to 'cancelled', zeros advance_balance, and voids/deletes GL voucher.
        """
        locked_advance = SupplierPayment.objects.select_for_update().get(id=advance.id)

        # Tenant isolation
        adv_owner = getattr(locked_advance.supplier, "owner", None)
        if adv_owner != user:
            raise PermissionError(f"Cross-tenant violation: Advance #{locked_advance.id} does not belong to user {user}.")

        if not locked_advance.is_advance:
            raise ValueError(f"Payment #{locked_advance.id} is not an advance payment.")

        if locked_advance.status == "cancelled":
            raise ValueError(f"Advance #{locked_advance.id} is already cancelled.")

        # Check for active child adjustments
        active_adjustments_count = locked_advance.adjustments.filter(status="active").count()
        if active_adjustments_count > 0:
            raise ValueError(
                f"Cannot reverse advance #{locked_advance.id}: it has {active_adjustments_count} active adjustment(s). "
                f"Reverse all knock-offs/adjustments against bills before cancelling the advance."
            )

        # Check if advance balance was partially refunded
        active_refunds_total = locked_advance.refunds.filter(status="completed").aggregate(total=Sum("amount"))["total"] or Decimal("0.00")
        if active_refunds_total > 0:
            raise ValueError(
                f"Cannot reverse advance #{locked_advance.id}: it has ₹{active_refunds_total} in completed refunds. "
                f"Partially refunded advances cannot be cancelled as untouched advances."
            )

        if locked_advance.advance_balance != locked_advance.amount:
            raise ValueError(
                f"Cannot reverse advance #{locked_advance.id}: advance balance (₹{locked_advance.advance_balance}) "
                f"does not match initial amount (₹{locked_advance.amount})."
            )

        locked_advance.status = "cancelled"
        locked_advance.advance_balance = Decimal("0.00")
        audit_stamp = f"[Advance Reversed by {user.username} on {timezone.now().strftime('%Y-%m-%d %H:%M')}: {reason}]"
        locked_advance.notes = f"{locked_advance.notes or ''} {audit_stamp}".strip()
        locked_advance.save(update_fields=["status", "advance_balance", "notes"])

        # Void GL voucher
        from ledger.services.posting import post_supplier_payment
        post_supplier_payment(locked_advance.id)

        return locked_advance

    @staticmethod
    def recalculate_advance_balance(advance: SupplierPayment) -> Tuple[Decimal, Decimal, bool]:
        """
        Calculates and verifies the integrity of the stored advance_balance using structured records:
        Calculated = advance.amount - sum(active_adjustments) - sum(completed_refunds)
        Returns (stored_balance, calculated_balance, is_reconciled).
        """
        stored = quantize_money(advance.advance_balance)
        original = quantize_money(advance.amount)

        adjusted = advance.adjustments.filter(status="active").aggregate(total=Sum("adjusted_amount"))["total"] or Decimal("0.00")
        adjusted = quantize_money(adjusted)

        # Use structured SupplierAdvanceRefund records
        refunded = advance.refunds.filter(status="completed").aggregate(total=Sum("amount"))["total"] or Decimal("0.00")
        refunded = quantize_money(refunded)

        calculated = max(Decimal("0.00"), original - adjusted - refunded)
        is_reconciled = (stored == calculated)

        return stored, calculated, is_reconciled


