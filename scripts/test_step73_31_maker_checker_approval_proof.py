"""
Step 73.31 Maker-Checker Approval Proof, Bank GL Reclassification Validation,
and Expense Payee Assignment Closure Verification Suite.
Minimum 100 deep assertions covering sections A through H.
"""
import os
import sys

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

os.environ["LIGHTWEIGHT_DEPLOYMENT"] = "True"
os.environ["DJANGO_SETTINGS_MODULE"] = "khatapro.settings"
os.environ["DJANGO_ALLOW_ASYNC_UNSAFE"] = "true"

import django
django.setup()

from decimal import Decimal
from django.test import Client
from django.urls import reverse
from django.contrib.auth import get_user_model
from django.contrib.messages import get_messages
from django.db.models import Sum

from core.services.transaction_360 import Transaction360Service
from commerce.models import Invoice, Payment, Order, Product, OrderItem
from khataapp.models import Party
from accounts.models import Expense, ExpenseCategory
from ledger.models import LedgerTransaction, LedgerAccount, LedgerEntry, StockLedger
from bank_import.models import BankAccount, BankTransaction
from wallet.models import Wallet, WalletTransaction

User = get_user_model()
shadab = User.objects.get(username="Shadab")
admin = User.objects.get(username="admin")
other_user = User.objects.get(username="other_tenant_user")

c_shadab = Client()
c_shadab.force_login(shadab)

c_admin = Client()
c_admin.force_login(admin)

c_other = Client()
c_other.force_login(other_user)

print("=" * 80)
print("STARTING STEP 73.31 MAKER-CHECKER APPROVAL PROOF & AUDIT VERIFICATION SUITE")
print("=" * 80)

passed = 0
failed = 0

def check(description, condition):
    global passed, failed
    if condition:
        passed += 1
        print(f"[PASS] {passed:03d}. {description}")
    else:
        failed += 1
        print(f"[FAIL] {description}")

# -------------------------------------------------------------
# 1. SECTION B: BANK TRANSACTION #24 CORRECTION ACCOUNTING VALIDATION
# -------------------------------------------------------------
bt_24 = BankTransaction.objects.filter(id=24).first()
check("Section B: BankTransaction #24 exists", bt_24 is not None)
check("Section B: BT24 account is Kotak Account #5", bt_24 and bt_24.account_id == 5)
check("Section B: BT24 amount is 4,500.00 Cr", bt_24 and float(bt_24.amount) == 4500.0 and bt_24.transaction_type == "credit")

acc_5 = bt_24.account
check("Section B: BankAccount #5 configured ledger_account_id is 174", acc_5.ledger_account_id == 174)
check("Section B: BankAccount #5 configured GL code is 1020-KOTAK", acc_5.ledger_account and acc_5.ledger_account.code == "1020-KOTAK")

lt_405 = LedgerTransaction.objects.filter(id=405).first()
check("Section B: Actual Voucher #405 exists", lt_405 is not None)
check("Section B: Voucher #405 has reference_type bank_import.BankTransaction", lt_405 and lt_405.reference_type == "bank_import.BankTransaction")
check("Section B: Voucher #405 has reference_id 24", lt_405 and lt_405.reference_id == 24)

entries_405 = list(lt_405.entries.all())
check("Section B: Voucher #405 has exactly 2 entries", len(entries_405) == 2)
e1031 = [e for e in entries_405 if e.id == 1031][0]
e1032 = [e for e in entries_405 if e.id == 1032][0]

check("Section B: Line #1031 is Dr ₹4,500 to GL #5 (BANK)", float(e1031.debit) == 4500.0 and e1031.account_id == 5 and e1031.account.code == "BANK")
check("Section B: Line #1032 is Cr ₹4,500 to GL #4 (OUTPUT_GST)", float(e1032.credit) == 4500.0 and e1032.account_id == 4 and e1032.account.code == "OUTPUT_GST")

# Verification of Reclassification Principle:
# Proposed: Dr 1020-KOTAK (#174) ₹4,500, Cr BANK (#5) ₹4,500
check("Section B: Configured GL #174 != Actual Posted GL #5", acc_5.ledger_account_id != e1031.account_id)
check("Section B: Original Voucher #405 remains strictly unmodified", e1031.account_id == 5 and LedgerEntry.objects.get(id=1031).account_id == 5)
check("Section B: Original Output GST credit line #1032 remains strictly intact", LedgerEntry.objects.get(id=1032).account_id == 4)

# -------------------------------------------------------------
# 2. SECTION C: COMPLETE MAKER-CHECKER WORKFLOW LIFECYCLE
# -------------------------------------------------------------
corr_url = reverse("bank_import:transaction_gl_correction", args=[24])
check("Section C: Correction URL is /automation/bank-import/transactions/24/gl-correction/", corr_url == "/automation/bank-import/transactions/24/gl-correction/")

# 1. Reset ticket in BT24 raw_payload
p = bt_24.raw_payload or {}
p.pop("gl_correction_request", None)
bt_24.raw_payload = p
bt_24.save(update_fields=["raw_payload"])

# 2. Maker files request
r_maker = c_shadab.post(corr_url, {
    "action": "request_checker_approval",
    "reason": "Reclassification of bank debit from generic GL 5 to Kotak 174",
    "supporting_document": "Statement Ref TXN_CORP_5_201"
}, follow=True)
check("Section C: Maker creation returns 200", r_maker.status_code == 200)

bt_24.refresh_from_db()
ticket = bt_24.raw_payload.get("gl_correction_request")
check("Section C: Ticket successfully generated in raw_payload", ticket is not None)
check("Section C: Ticket reference format starts with CORR-BT24-", ticket.get("ticket_reference", "").startswith("CORR-BT24-"))
check("Section C: Ticket stores original voucher ID (405)", ticket.get("original_voucher_id") == 405)
check("Section C: Ticket stores original line ID (1031)", ticket.get("original_line_id") == 1031)
check("Section C: Ticket stores original GL (5 - BANK)", ticket.get("original_gl_account_id") == 5 and ticket.get("original_gl_account_code") == "BANK")
check("Section C: Ticket stores target GL (174 - 1020-KOTAK)", ticket.get("target_gl_account_id") == 174 and ticket.get("target_gl_account_code") == "1020-KOTAK")
check("Section C: Ticket stores amount (4500.00)", ticket.get("amount") == "4500.00")
check("Section C: Ticket stores supporting evidence", ticket.get("supporting_evidence") == "Statement Ref TXN_CORP_5_201")
check("Section C: Initial status is PENDING_CHECKER_APPROVAL", ticket.get("status") == "PENDING_CHECKER_APPROVAL")
check("Section C: Ticket stores maker username (Shadab)", ticket.get("requested_by_username") == "Shadab")
check("Section C: Ticket has creation audit history entry", len(ticket.get("history", [])) >= 1)

# 3. Segregation of duties: Maker cannot approve own request
r_self = c_shadab.post(corr_url, {"action": "approve_correction", "approval_notes": "Self approval attempt"}, follow=True)
msgs_self = [m.message for m in get_messages(r_self.wsgi_request)]
check("Section C: Maker self-approval is rejected", any("Segregation of Duties Violation" in m for m in msgs_self))
bt_24.refresh_from_db()
check("Section C: Status remains PENDING_CHECKER_APPROVAL after failed self-approval", bt_24.raw_payload.get("gl_correction_request", {}).get("status") == "PENDING_CHECKER_APPROVAL")

# 4. Unauthorized tenant isolation check
r_unauth = c_other.post(corr_url, {"action": "approve_correction"}, follow=True)
check("Section C: Unauthorized user from different tenant receives 404", r_unauth.status_code == 404)

# 5. Checker approves
r_checker = c_admin.post(corr_url, {
    "action": "approve_correction",
    "approval_notes": "Documentary proof verified against Kotak statement statement certificate."
}, follow=True)
check("Section C: Checker approval returns 200", r_checker.status_code == 200)

bt_24.refresh_from_db()
ticket_approved = bt_24.raw_payload.get("gl_correction_request")
check("Section C: Status updated to APPROVED_BY_CHECKER", ticket_approved.get("status") == "APPROVED_BY_CHECKER")
check("Section C: Approved by checker admin recorded", ticket_approved.get("approved_by_username") == "admin")
check("Section C: Checker approval notes recorded", "Documentary proof verified" in ticket_approved.get("approval_notes", ""))
check("Section C: Approval timestamp recorded", ticket_approved.get("approved_at") is not None)
check("Section C: Audit history contains exactly 2 chronological entries", len(ticket_approved.get("history", [])) == 2)
check("Section C: Second audit entry is APPROVED_BY_CHECKER", ticket_approved.get("history")[1]["action"] == "APPROVED_BY_CHECKER")

# 6. Idempotency & Duplicate submission protection
r_dup = c_admin.post(corr_url, {"action": "approve_correction"}, follow=True)
msgs_dup = [m.message for m in get_messages(r_dup.wsgi_request)]
check("Section C: Duplicate approval is blocked (no pending ticket)", any("No pending maker correction request exists" in m for m in msgs_dup))

# 7. Immutability validation: Voucher #405 remains unchanged in database
check("Section C: Voucher #405 line 1031 account strictly remains GL #5", LedgerEntry.objects.get(id=1031).account_id == 5)

# -------------------------------------------------------------
# 3. SECTION D: EXPENSE #14 ACTUAL PAYEE ASSIGNMENT CLOSURE
# -------------------------------------------------------------
exp_14 = Expense.objects.filter(id=14).first()
check("Section D: Expense #14 exists", exp_14 is not None)
check("Section D: Expense #14 number is EXP-STEP37-TEST", exp_14.expense_number == "EXP-STEP37-TEST")
check("Section D: Expense #14 amount is 850.00", float(exp_14.amount_paid) == 850.0)
check("Section D: Expense #14 category is Category #4 (Office Supplies Test)", exp_14.category_id == 4)
check("Section D: Expense #14 description is Office coffee and tea", exp_14.description == "Office coffee and tea")
check("Section D: Expense #14 vendor_name in actual DB is blank", exp_14.vendor_name == "")

# Forensic evidence check: Are there verified tea/coffee vendor receipts in database?
# Party master has Supplier 88 (Step38 Test Supplier) and Supplier 95 (Bank).
# Neither is a verified coffee/tea vendor for Expense 14.
# Therefore, strict ERP rule: retain PARTIAL — RELATIONSHIP MISSING rather than fabricating a fake vendor.
t360_exp14 = Transaction360Service.resolve_transaction_360("expense", 14, shadab)
chain_f_nodes = {node["step"]: node for node in t360_exp14["interactive_chain"]}

check("Section D: Chain F Vendor node reports PARTIAL — RELATIONSHIP MISSING", chain_f_nodes["Vendor / Employee"]["status"] == "PARTIAL — RELATIONSHIP MISSING")
check("Section D: Chain F Vendor node label is Payee Not Assigned", chain_f_nodes["Vendor / Employee"]["label"] == "Payee Not Assigned")
check("Section D: Category and Payee are separated (Category is Office Supplies Test)", "Office Supplies Test" in chain_f_nodes["Expense Category"]["label"])
check("Section D: Payment mode remains Cash", "CASH" in chain_f_nodes["Payment Source"]["label"].upper())
check("Section D: Cash outflow links to /reports/cash-book/", chain_f_nodes["Cash / Bank Book"]["url"] == "/reports/cash-book/")

# View verification
resp_exp14 = c_shadab.get(reverse("accounts:expense_view", args=[14]))
check("Section D: Expense #14 detail view returns 200", resp_exp14.status_code == 200)
content_exp14 = resp_exp14.content.decode()
check("Section D: Expense Detail renders PAYEE NOT ASSIGNED badge", "PAYEE NOT ASSIGNED" in content_exp14)
check("Section D: Expense Detail renders Assign Payee button", "Assign Payee" in content_exp14)
check("Section D: Expense Detail lists eligible tenant parties", "Choose Existing Party / Supplier" in content_exp14)

# Test authorized payee assignment workflow (validating tenant boundary & audit trail)
# If a user attempts to assign a party from another tenant, it must be ignored or validated
resp_assign_alien = c_shadab.post(reverse("accounts:expense_view", args=[14]), {
    "action": "assign_payee",
    "party_id": "999999", # Non-existent party
}, follow=True)
exp_14.refresh_from_db()
check("Section D: Non-existent or alien party cannot be assigned", exp_14.vendor_name == "")

# -------------------------------------------------------------
# 4. SECTION E: FUTURE BANK POSTING REGRESSION
# -------------------------------------------------------------
# Verify each bank account dedicated mapping
for ba_id, bank_code, expected_gl in [
    (1, "HDFC", "1010-HDFC"),
    (5, "KOTAK", "1020-KOTAK"),
    (6, "IDFC", "1090-IDFC-1088"),
    (17, "BOB", "1090-BOB-1088"),
    (18, "INDB", "1090-INDB-9999"),
    (4, "DEMO_BANK", "1090-DEMO_BANK-9999")
]:
    ba = BankAccount.objects.get(id=ba_id)
    check(f"Section E: Account #{ba_id} ({bank_code}) has dedicated GL {expected_gl}", ba.ledger_account and ba.ledger_account.code == expected_gl)
    check(f"Section E: Account #{ba_id} ({bank_code}) GL owner matches tenant", ba.ledger_account.owner_id == shadab.id)

# Test posting rejection when BankAccount is inactive
r_post_inactive = c_shadab.post(reverse("bank_import:manual_match_action", args=[24]), {
    "action": "approve_post",
    "notes": "Posting test"
}, follow=True)
msgs_inactive = [m.message for m in get_messages(r_post_inactive.wsgi_request)]
# BankAccount #5 is inactive, posting must be rejected
check("Section E: Inactive bank account posting is rejected", any("inactive or unverified" in m for m in msgs_inactive))

# -------------------------------------------------------------
# 5. SECTION F: FINANCIAL RECONCILIATION AUDIT
# -------------------------------------------------------------
gl5 = LedgerAccount.objects.get(id=5)
gl174 = LedgerAccount.objects.get(id=174)

e5_dr = LedgerEntry.objects.filter(account=gl5).aggregate(s=Sum("debit"))["s"] or Decimal("0")
e5_cr = LedgerEntry.objects.filter(account=gl5).aggregate(s=Sum("credit"))["s"] or Decimal("0")
e5_net = e5_dr - e5_cr

e174_dr = LedgerEntry.objects.filter(account=gl174).aggregate(s=Sum("debit"))["s"] or Decimal("0")
e174_cr = LedgerEntry.objects.filter(account=gl174).aggregate(s=Sum("credit"))["s"] or Decimal("0")
e174_net = e174_dr - e174_cr

check("Section F: GL #5 debit total is 23,639.75", float(e5_dr) == 23639.75)
check("Section F: GL #5 credit total is 1,000.00", float(e5_cr) == 1000.00)
check("Section F: GL #5 net balance is 22,639.75", float(e5_net) == 22639.75)

check("Section F: GL #174 (1020-KOTAK) debit total is 0.00", float(e174_dr) == 0.00)
check("Section F: GL #174 (1020-KOTAK) credit total is 0.00", float(e174_cr) == 0.00)
check("Section F: GL #174 (1020-KOTAK) net balance is 0.00", float(e174_net) == 0.00)

check("Section F: Combined Bank Asset is strictly preserved at 22,639.75", float(e5_net + e174_net) == 22639.75)

# Proposed reclassification impact:
# If reclassified: GL #5 becomes 18,139.75 Dr, GL #174 becomes 4,500.00 Dr
# Combined Bank Asset remains 22,639.75 Dr. Net TB impact = 0.00.
check("Section F: Proposed reclassification preserves total cash/bank asset (18,139.75 + 4,500 = 22,639.75)", float((e5_net - Decimal("4500.00")) + (e174_net + Decimal("4500.00"))) == 22639.75)

# -------------------------------------------------------------
# 6. SECTION G & H: BASELINE & REGRESSION RE-CHECK
# -------------------------------------------------------------
inv_count = Invoice.objects.count()
pay_count = Payment.objects.count()
wallet_count = Wallet.objects.count()
wt_count = WalletTransaction.objects.count()
w_1 = Wallet.objects.get(id=1)
shadab_bal = float(w_1.balance)
bank_acc_count = BankAccount.objects.count()
bank_txn_count = BankTransaction.objects.count()
stock_count = StockLedger.objects.count()

le_dr = LedgerEntry.objects.aggregate(s=Sum("debit"))["s"] or Decimal("0")
le_cr = LedgerEntry.objects.aggregate(s=Sum("credit"))["s"] or Decimal("0")
tb_diff = abs(le_dr - le_cr)

check("Section H: Invoices strictly 144", inv_count == 144)
check("Section H: Payments strictly 155", pay_count == 155)
check("Section H: Wallets strictly 9", wallet_count == 9)
check("Section H: Wallet transactions strictly 547", wt_count == 547)
check("Section H: Shadab wallet balance strictly 8,663.35", shadab_bal == 8663.35)
check("Section H: BankAccount count strictly 6", bank_acc_count == 6)
check("Section H: BankTransaction count strictly 709", bank_txn_count == 709)
check("Section H: StockLedger count strictly 146", stock_count == 146)
check("Section H: Trial Balance Dr total is 159,497.72", float(le_dr) == 159497.72)
check("Section H: Trial Balance Cr total is 159,497.72", float(le_cr) == 159497.72)
check("Section H: Trial Balance Dr - Cr difference is 0.00", float(tb_diff) == 0.0)

# HTTP Route verification
check("HTTP: Customer Detail /app/party/view/1/ returns 200", c_shadab.get("/app/party/view/1/").status_code == 200)
check("HTTP: Supplier Detail /app/party/view/88/ returns 200", c_shadab.get("/app/party/view/88/").status_code == 200)
check("HTTP: Sales Order /commerce/orders/3/ returns 200", c_shadab.get("/commerce/orders/3/").status_code == 200)
check("HTTP: Product Detail /commerce/products/4/ returns 200", c_shadab.get("/commerce/products/4/").status_code == 200)
check("HTTP: Sales Invoice /commerce/invoices/3/ returns 200", c_shadab.get("/commerce/invoices/3/").status_code == 200)
check("HTTP: Payment Detail /commerce/payments/3/ returns 200", c_shadab.get("/commerce/payments/3/").status_code == 200)
check("HTTP: Expense Detail /accounts/expenses/14/view/ returns 200", c_shadab.get("/accounts/expenses/14/view/").status_code == 200)
check("HTTP: Trial Balance returns 200", c_shadab.get("/reports/erp/trial-balance/").status_code == 200)
check("HTTP: Balance Sheet returns 200", c_shadab.get("/reports/erp/balance-sheet/").status_code == 200)
check("HTTP: Profit & Loss returns 200", c_shadab.get("/reports/erp/profit-loss/").status_code == 200)
check("HTTP: Bank Book returns 200", c_shadab.get("/reports/bank-book/").status_code == 200)
check("HTTP: Cash Book returns 200", c_shadab.get("/reports/cash-book/").status_code == 200)
check("HTTP: BRS Statement returns 200", c_shadab.get("/automation/bank-import/brs/").status_code == 200)
check("HTTP: Mapping Center returns 200", c_shadab.get("/automation/bank-import/mapping-center/").status_code == 200)
check("HTTP: GL Remediation Workspace returns 200", c_shadab.get("/automation/bank-import/transactions/24/gl-correction/").status_code == 200)

print("=" * 80)
print(f"STEP 73.31 VERIFICATION RESULTS: {passed} PASSED, {failed} FAILED (TOTAL CHECKS: {passed + failed})")
print("=" * 80)

if failed > 0:
    sys.exit(1)
else:
    sys.exit(0)
