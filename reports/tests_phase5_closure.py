from decimal import Decimal
from django.contrib.auth import get_user_model
from django.db.models import Sum
from django.test import TestCase, Client
from django.utils import timezone
from ledger.models import LedgerAccount, LedgerEntry
from ledger.services.posting import GLLine, post_immutable_gl_transaction

User = get_user_model()


class Phase5ClosureTests(TestCase):
    def setUp(self):
        self.user_a = User.objects.create_user(
            username="p5_user_a",
            email="p5_a@example.com",
            password="Password@123",
        )
        self.user_b = User.objects.create_user(
            username="p5_user_b",
            email="p5_b@example.com",
            password="Password@123",
        )
        self.cash = LedgerAccount.objects.create(
            owner=self.user_a,
            code="1001",
            name="Cash A/c",
            account_type=LedgerAccount.AccountType.ASSET,
        )
        self.bank = LedgerAccount.objects.create(
            owner=self.user_a,
            code="1002",
            name="Bank A/c",
            account_type=LedgerAccount.AccountType.ASSET,
        )
        self.capital = LedgerAccount.objects.create(
            owner=self.user_a,
            code="3001",
            name="Capital A/c",
            account_type=LedgerAccount.AccountType.EQUITY,
        )
        self.sales = LedgerAccount.objects.create(
            owner=self.user_a,
            code="4001",
            name="Sales A/c",
            account_type=LedgerAccount.AccountType.INCOME,
        )
        self.expense = LedgerAccount.objects.create(
            owner=self.user_a,
            code="5001",
            name="Rent Expense A/c",
            account_type=LedgerAccount.AccountType.EXPENSE,
        )

        today = timezone.localdate()
        # 1. Capital introduction: Dr Cash 10000, Cr Capital 10000
        post_immutable_gl_transaction(
            owner=self.user_a,
            voucher_type="JOURNAL",
            reference_type="SYNTHETIC",
            reference_id=1,
            date=today,
            reference_no="CAP-001",
            lines=[
                GLLine(account=self.cash, debit=Decimal("10000.00"), credit=Decimal("0.00")),
                GLLine(account=self.capital, debit=Decimal("0.00"), credit=Decimal("10000.00")),
            ],
        )
        # 2. Cash Sales: Dr Cash 5000, Cr Sales 5000
        post_immutable_gl_transaction(
            owner=self.user_a,
            voucher_type="SALES",
            reference_type="SYNTHETIC",
            reference_id=2,
            date=today,
            reference_no="SAL-001",
            lines=[
                GLLine(account=self.cash, debit=Decimal("5000.00"), credit=Decimal("0.00")),
                GLLine(account=self.sales, debit=Decimal("0.00"), credit=Decimal("5000.00")),
            ],
        )
        # 3. Bank Deposit: Dr Bank 4000, Cr Cash 4000
        post_immutable_gl_transaction(
            owner=self.user_a,
            voucher_type="CONTRA",
            reference_type="SYNTHETIC",
            reference_id=3,
            date=today,
            reference_no="BNK-001",
            lines=[
                GLLine(account=self.bank, debit=Decimal("4000.00"), credit=Decimal("0.00")),
                GLLine(account=self.cash, debit=Decimal("0.00"), credit=Decimal("4000.00")),
            ],
        )
        # 4. Rent Expense via Bank: Dr Expense 1500, Cr Bank 1500
        post_immutable_gl_transaction(
            owner=self.user_a,
            voucher_type="PAYMENT",
            reference_type="SYNTHETIC",
            reference_id=4,
            date=today,
            reference_no="EXP-001",
            lines=[
                GLLine(account=self.expense, debit=Decimal("1500.00"), credit=Decimal("0.00")),
                GLLine(account=self.bank, debit=Decimal("0.00"), credit=Decimal("1500.00")),
            ],
        )

    def test_accounting_equations_reconcile(self):
        lines = LedgerEntry.objects.filter(account__owner=self.user_a)
        totals = lines.aggregate(dr=Sum("debit"), cr=Sum("credit"))
        # Trial Balance: Total Debit == Total Credit (20500.00)
        self.assertEqual(totals["dr"], Decimal("20500.00"))
        self.assertEqual(totals["cr"], Decimal("20500.00"))

        # P&L: Income (5000) - Expenses (1500) = Net Profit (3500)
        income = lines.filter(account__account_type=LedgerAccount.AccountType.INCOME).aggregate(
            cr=Sum("credit"), dr=Sum("debit")
        )
        net_income = (income["cr"] or Decimal("0")) - (income["dr"] or Decimal("0"))
        exp = lines.filter(account__account_type=LedgerAccount.AccountType.EXPENSE).aggregate(
            dr=Sum("debit"), cr=Sum("credit")
        )
        net_expense = (exp["dr"] or Decimal("0")) - (exp["cr"] or Decimal("0"))
        net_profit = net_income - net_expense
        self.assertEqual(net_profit, Decimal("3500.00"))

        # Cash Book: 0 + 15000 - 4000 = 11000
        cash_agg = lines.filter(account=self.cash).aggregate(dr=Sum("debit"), cr=Sum("credit"))
        self.assertEqual((cash_agg["dr"] or 0) - (cash_agg["cr"] or 0), Decimal("11000.00"))

        # Bank Book: 0 + 4000 - 1500 = 2500
        bank_agg = lines.filter(account=self.bank).aggregate(dr=Sum("debit"), cr=Sum("credit"))
        self.assertEqual((bank_agg["dr"] or 0) - (bank_agg["cr"] or 0), Decimal("2500.00"))

        # Balance Sheet: Assets (11000 + 2500 = 13500) == Equity (10000) + Retained Earnings (3500)
        assets = Decimal("11000.00") + Decimal("2500.00")
        equity_plus_re = Decimal("10000.00") + net_profit
        self.assertEqual(assets, equity_plus_re)

    def test_cross_owner_report_isolation(self):
        client_b = Client()
        client_b.force_login(self.user_b)
        report_urls = [
            "/reports/erp/trial-balance/",
            "/reports/profit-loss/",
            "/reports/balance-sheet/",
            "/reports/cash-book/",
            "/reports/bank-book/",
            "/reports/day-book/",
            "/reports/party-ledger/",
            "/reports/audit-trail/",
        ]
        for url in report_urls:
            for suffix in ["", "?company_id=999&branch_id=999"]:
                resp = client_b.get(url + suffix)
                self.assertIn(resp.status_code, (200, 302, 403))
                if resp.status_code == 200:
                    self.assertNotContains(resp, "Rent Expense A/c")
                    self.assertNotContains(resp, "20500.00")

    def test_branch_role_assignment_report_isolation(self):
        from core_settings.models import BranchRoleAssignment

        BranchRoleAssignment.objects.create(
            user=self.user_b,
            branch_id="branch-b-001",
            role="staff",
        )
        client_b = Client()
        client_b.force_login(self.user_b)
        for url in [
            "/reports/erp/trial-balance/",
            "/reports/profit-loss/",
            "/reports/balance-sheet/",
            "/reports/cash-book/",
            "/reports/bank-book/",
            "/reports/day-book/",
            "/reports/party-ledger/",
            "/reports/audit-trail/",
        ]:
            resp = client_b.get(url + "?branch_id=branch-a-001&company_id=1")
            self.assertIn(resp.status_code, (200, 302, 403))
            if resp.status_code == 200:
                self.assertNotContains(resp, "Rent Expense A/c")
                self.assertNotContains(resp, "20500.00")
