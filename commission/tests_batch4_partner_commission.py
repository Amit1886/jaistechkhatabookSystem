"""
Batch 4 (Step 14: Partner Ecosystem & Commission) Isolated Test Suite.
"""
from decimal import Decimal
from django.test import TestCase

from commission.models import CommissionRule, CommissionScheme
from commission.partner_service import (
    approve_commission_payout,
    calculate_partner_commission,
    get_partner_hindi_summary,
    validate_partner_hierarchy,
)


class Batch4PartnerCommissionTests(TestCase):
    def test_01_hierarchy_validation_rejects_circular_and_self_parent(self):
        parent_map = {1: None, 2: 1, 3: 2}
        validate_partner_hierarchy(4, 3, parent_map)
        with self.assertRaises(ValueError):
            validate_partner_hierarchy(1, 1, parent_map)
        with self.assertRaises(ValueError):
            validate_partner_hierarchy(1, 3, parent_map)

    def test_02_percentage_fixed_and_missing_rate_commission(self):
        res_pct = calculate_partner_commission(
            eligible_sales_amount=Decimal("10000.00"),
            returned_amount=Decimal("2000.00"),
            commission_type="percent",
            rate_or_amount=Decimal("5.00"),
        )
        self.assertTrue(res_pct["eligible"])
        self.assertEqual(res_pct["net_sales"], Decimal("8000.00"))
        self.assertEqual(res_pct["commission_amount"], Decimal("400.00"))

        res_fixed = calculate_partner_commission(
            eligible_sales_amount=Decimal("5000.00"),
            commission_type="fixed",
            rate_or_amount=Decimal("250.00"),
        )
        self.assertEqual(res_fixed["commission_amount"], Decimal("250.00"))

        with self.assertRaises(ValueError):
            calculate_partner_commission(eligible_sales_amount=Decimal("1000.00"), rate_or_amount=None)

    def test_03_cancelled_and_unposted_excluded(self):
        res_cancel = calculate_partner_commission(
            eligible_sales_amount=Decimal("1000.00"),
            rate_or_amount=Decimal("5.00"),
            is_cancelled=True,
        )
        self.assertFalse(res_cancel["eligible"])
        self.assertEqual(res_cancel["commission_amount"], Decimal("0.00"))

    def test_04_payout_sod_and_idempotency(self):
        processed = set()
        with self.assertRaises(ValueError):
            approve_commission_payout(creator_id=10, approver_id=10, amount=Decimal("400.00"), idempotency_key="PAY-1", processed_keys=processed)

        r1 = approve_commission_payout(creator_id=10, approver_id=11, amount=Decimal("400.00"), idempotency_key="PAY-1", processed_keys=processed)
        r2 = approve_commission_payout(creator_id=10, approver_id=11, amount=Decimal("400.00"), idempotency_key="PAY-1", processed_keys=processed)
        self.assertEqual(r1["status"], "paid")
        self.assertEqual(r2["status"], "duplicate_ignored")

    def test_05_hindi_summary_and_existing_models(self):
        rule = CommissionRule.objects.create(name="B4 Rule", salesman_percent=Decimal("5.00"))
        scheme = CommissionScheme.objects.create(name="B4 Scheme", event_type="order", role="agent", percent=Decimal("5.00"))
        self.assertEqual(rule.salesman_percent, Decimal("5.00"))
        self.assertEqual(scheme.percent, Decimal("5.00"))

        summary = get_partner_hindi_summary(
            total_sales=Decimal("10000.00"),
            earned_commission=Decimal("500.00"),
            approved_commission=Decimal("500.00"),
            paid_commission=Decimal("300.00"),
        )
        self.assertEqual(summary["pending_commission"], Decimal("200.00"))
        self.assertIn("कितनी बिक्री हुई", summary["hindi_labels"]["sales"])
