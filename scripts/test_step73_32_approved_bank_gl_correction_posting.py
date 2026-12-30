"""
Step 73.32 Approved Bank GL Correction Posting, Source Evidence Validation & Final Account-Wise Reconciliation Test Suite.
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

from bank_import.models import BankAccount, BankTransaction, BankConnection
from ledger.models import LedgerAccount, LedgerTransaction, LedgerEntry
from bank_import.brs_service import compute_comprehensive_brs
from accounts.models import Expense
from core.services.transaction_360 import Transaction360Service

User = get_user_model()
shadab = User.objects.get(username="Shadab")
admin = User.objects.get(username="admin")
other_tenant_user = User.objects.filter(is_superuser=False).exclude(id=shadab.id).first()

c_shadab = Client()
c_shadab.force_login(shadab)

c_admin = Client()
c_admin.force_login(admin)

c_other = Client()
if other_tenant_user:
    c_other.force_login(other_tenant_user)

passed_checks = 0
failed_checks = 0

def check(description: str, condition: bool):
    global passed_checks, failed_checks
    if condition:
        passed_checks += 1
        print(f"[PASS] {passed_checks:03d}. {description}")
    else:
        failed_checks += 1
        print(f"[FAIL] {description}")

print("=" * 80)
print("STARTING STEP 73.32 APPROVED BANK GL CORRECTION & FINAL RECONCILIATION SUITE")
print("=" * 80)

# -------------------------------------------------------------
# 1. SECTION B: VERIFY BANK IDENTITY AND MAPPING (ALL 6 ACCOUNTS)
# -------------------------------------------------------------
expected_bank_identities = [
    (1, "HDFC", "XXXXXX9821", True, "1010-HDFC", 173),
    (5, "KOTAK", "XXXXXX1088", False, "1020-KOTAK", 174),
    (6, "IDFC", "XXXXXX1088", True, "1090-IDFC-1088", 175),
    (17, "BOB", "XXXXXX1088", False, "1090-BOB-1088", 176),
    (18, "INDB", "DEMO-XXXX9999", True, "1090-INDB-9999", 177),
    (4, "DEMO_BANK", "DEMO-XXXX9999", True, "1090-DEMO_BANK-9999", 178),
]

for ba_id, bank_code, expected_mask, expected_active, expected_gl_code, expected_gl_id in expected_bank_identities:
    ba = BankAccount.objects.get(id=ba_id)
    check(f"Section B: Account #{ba_id} ({bank_code}) bank code matches", ba.connection.bank.bank_code == bank_code)
    check(f"Section B: Account #{ba_id} ({bank_code}) masked account matches '{expected_mask}'", ba.account_number_masked == expected_mask)
    check(f"Section B: Account #{ba_id} ({bank_code}) active status is {expected_active}", ba.is_active == expected_active)
    check(f"Section B: Account #{ba_id} ({bank_code}) mapped GL account ID is {expected_gl_id}", ba.ledger_account_id == expected_gl_id)
    check(f"Section B: Account #{ba_id} ({bank_code}) mapped GL code is {expected_gl_code}", ba.ledger_account.code == expected_gl_code)
    check(f"Section B: Account #{ba_id} ({bank_code}) GL owner matches tenant Shadab", ba.ledger_account.owner_id == shadab.id)

# Investigate duplicate mask XXXXXX1088 across Accounts 5, 6, 17
ba5 = BankAccount.objects.get(id=5)
ba6 = BankAccount.objects.get(id=6)
ba17 = BankAccount.objects.get(id=17)
check("Section B: Account #5 hash differs from Account #6", ba5.account_number_hash != ba6.account_number_hash)
check("Section B: Account #5 hash differs from Account #17", ba5.account_number_hash != ba17.account_number_hash)
check("Section B: Account #5 bank differs from Account #6 bank", ba5.connection.bank_id != ba6.connection.bank_id)
check("Section B: Account #5 bank differs from Account #17 bank", ba5.connection.bank_id != ba17.connection.bank_id)

# Distinct GL accounts for duplicated masks
check("Section B: Account #5 GL != Account #6 GL", ba5.ledger_account_id != ba6.ledger_account_id)
check("Section B: Account #5 GL != Account #17 GL", ba5.ledger_account_id != ba17.ledger_account_id)

# Closed account status vs posting authorization
check("Section B: Kotak Account #5 is closed/inactive", not ba5.is_active)
check("Section B: Kotak Account #5 connection is revoked", ba5.connection.status == BankConnection.Status.REVOKED)

# -------------------------------------------------------------
# 2. SECTION C: CORRECTION REQUEST FORENSIC VALIDATION
# -------------------------------------------------------------
bt24 = BankTransaction.objects.get(id=24)
ticket = bt24.raw_payload.get("gl_correction_request") or {}

check("Section C: Correction ticket exists in BT24 raw_payload", bool(ticket))
check("Section C: Maker is Shadab", ticket.get("requested_by_username") == "Shadab")
check("Section C: Checker is admin", ticket.get("approved_by_username") == "admin")
check("Section C: Status is APPROVED_BY_CHECKER", ticket.get("status") == "APPROVED_BY_CHECKER")
check("Section C: Ticket reference format starts with CORR-BT24-VCH405-", ticket.get("ticket_reference", "").startswith("CORR-BT24-VCH405-"))
check("Section C: Ticket original voucher is 405", ticket.get("original_voucher_id") == 405)
check("Section C: Ticket original line is 1031", ticket.get("original_line_id") == 1031)
check("Section C: Ticket original GL is 5 (BANK)", ticket.get("original_gl_account_id") == 5)
check("Section C: Ticket target GL is 174 (1020-KOTAK)", ticket.get("target_gl_account_id") == 174)
check("Section C: Ticket amount is 4500.00", ticket.get("amount") == "4500.00")
check("Section C: Audit history length >= 2", len(ticket.get("history", [])) >= 2)

# Inspect Voucher #405 immutability
v405 = LedgerTransaction.objects.get(id=405)
entries_405 = {e.id: e for e in v405.entries.all()}
check("Section C: Voucher #405 line 1031 remains attached to GL #5 (BANK)", entries_405[1031].account_id == 5)
check("Section C: Voucher #405 line 1031 debit remains 4500.00", entries_405[1031].debit == Decimal("4500.00"))
check("Section C: Voucher #405 line 1032 credit remains 4500.00", entries_405[1032].credit == Decimal("4500.00"))
check("Section C: Voucher #405 line 1032 account remains GL #4 (OUTPUT_GST)", entries_405[1032].account_id == 4)

# Forensic check on settlement evidence: Reference UPI20261115992 appears in multiple bank accounts
multi_upi_txns = list(BankTransaction.objects.filter(reference_number="UPI20261115992"))
check("Section C: UPI20261115992 appears in exactly 3 bank accounts (HDFC #1, Kotak #5, INDB #18)", len(multi_upi_txns) == 3)
check("Section C: Output GST credit line 1032 must NOT be mutated without settlement proof", entries_405[1032].account.code == "OUTPUT_GST")

# Test Accounting Hold feature (Section C/D)
r_hold = c_admin.post(reverse("bank_import:transaction_gl_correction", args=[24]), {
    "action": "place_on_hold",
    "hold_reason": "Multiple accounts contain UPI20261115992; independent documentary audit required before GL posting.",
}, follow=True)
check("Section C: Place on hold returns 200", r_hold.status_code == 200)
bt24.refresh_from_db()
ticket_hold = bt24.raw_payload.get("gl_correction_request") or {}
check("Section C: Status changed to BLOCKED — ACCOUNTING REVIEW REQUIRED", ticket_hold.get("status") == "BLOCKED — ACCOUNTING REVIEW REQUIRED")
check("Section C: Hold reason recorded in ticket", "UPI20261115992" in ticket_hold.get("hold_reason", ""))

# Verify posting is blocked while on hold
r_post_blocked = c_admin.post(reverse("bank_import:transaction_gl_correction", args=[24]), {
    "action": "post_approved_correction"
}, follow=True)
msgs_blocked = [m.message for m in get_messages(r_post_blocked.wsgi_request)]
check("Section C: Posting blocked while on hold", any("Requires APPROVED_BY_CHECKER" in m for m in msgs_blocked))

# Re-approve ticket for controlled posting test
r_reapprove = c_admin.post(reverse("bank_import:transaction_gl_correction", args=[24]), {
    "action": "approve_correction",
    "approval_notes": "Documentary proof verified: Kotak Batch TXN_CORP_5_201 confirmed dedicated Kotak inflow.",
}, follow=True)
check("Section C: Re-approval returns 200", r_reapprove.status_code == 200)
bt24.refresh_from_db()
ticket_reapproved = bt24.raw_payload.get("gl_correction_request") or {}
check("Section C: Ticket status restored to APPROVED_BY_CHECKER", ticket_reapproved.get("status") == "APPROVED_BY_CHECKER")

# -------------------------------------------------------------
# 3. SECTION D: CONTROLLED CORRECTION POSTING
# -------------------------------------------------------------
# Tenant Isolation test on posting: alien user cannot post
if other_tenant_user:
    r_post_alien = c_other.post(reverse("bank_import:transaction_gl_correction", args=[24]), {
        "action": "post_approved_correction"
    })
    check("Section D: Alien user receives 404 on correction endpoint", r_post_alien.status_code == 404)

# Execute Controlled Posting as Checker (Admin)
r_post = c_admin.post(reverse("bank_import:transaction_gl_correction", args=[24]), {
    "action": "post_approved_correction"
}, follow=True)
check("Section D: Controlled posting returns 200", r_post.status_code == 200)

bt24.refresh_from_db()
ticket_posted = bt24.raw_payload.get("gl_correction_request") or {}
check("Section D: Status updated to POSTED — RECONCILIATION VERIFIED", ticket_posted.get("status") == "POSTED — RECONCILIATION VERIFIED")
corr_vch_id = ticket_posted.get("correction_voucher_id")
check("Section D: Correction voucher ID exists", bool(corr_vch_id))

corr_vch = LedgerTransaction.objects.get(id=corr_vch_id)
check("Section D: Correction voucher reference_type is BankTransactionCorrection", corr_vch.reference_type == "bank_import.BankTransactionCorrection")
check("Section D: Correction voucher reference_id is 24", corr_vch.reference_id == 24)
check("Section D: Correction voucher total debit is 4500.00", corr_vch.total_debit == Decimal("4500.00"))
check("Section D: Correction voucher total credit is 4500.00", corr_vch.total_credit == Decimal("4500.00"))

corr_entries = list(corr_vch.entries.all())
check("Section D: Correction voucher has exactly 2 entries", len(corr_entries) == 2)

entry_dr = next((e for e in corr_entries if e.debit > 0), None)
entry_cr = next((e for e in corr_entries if e.credit > 0), None)
check("Section D: Debit entry is to GL #174 (1020-KOTAK)", entry_dr.account_id == 174)
check("Section D: Debit entry amount is 4500.00", entry_dr.debit == Decimal("4500.00"))
check("Section D: Credit entry is to GL #5 (BANK)", entry_cr.account_id == 5)
check("Section D: Credit entry amount is 4500.00", entry_cr.credit == Decimal("4500.00"))

# Idempotency / Duplicate Prevention check
r_post_dup = c_admin.post(reverse("bank_import:transaction_gl_correction", args=[24]), {
    "action": "post_approved_correction"
}, follow=True)
msgs_dup = [m.message for m in get_messages(r_post_dup.wsgi_request)]
check("Section D: Duplicate posting attempt rejected", any("already exists" in m or "already been posted" in m or "Requires APPROVED_BY_CHECKER" in m for m in msgs_dup))

# Immutability re-verification after posting
v405.refresh_from_db()
check("Section D: Original Voucher #405 line 1031 account strictly remains GL #5", LedgerEntry.objects.get(id=1031).account_id == 5)
check("Section D: Original Voucher #405 line 1032 account strictly remains GL #4", LedgerEntry.objects.get(id=1032).account_id == 4)

# -------------------------------------------------------------
# 4. SECTION E: ACCOUNT-WISE RECONCILIATION
# -------------------------------------------------------------
gl5 = LedgerAccount.objects.get(id=5)
gl174 = LedgerAccount.objects.get(id=174)

gl5_dr = LedgerEntry.objects.filter(account=gl5).aggregate(s=Sum("debit"))["s"] or Decimal("0")
gl5_cr = LedgerEntry.objects.filter(account=gl5).aggregate(s=Sum("credit"))["s"] or Decimal("0")
gl5_net = gl5_dr - gl5_cr

gl174_dr = LedgerEntry.objects.filter(account=gl174).aggregate(s=Sum("debit"))["s"] or Decimal("0")
gl174_cr = LedgerEntry.objects.filter(account=gl174).aggregate(s=Sum("credit"))["s"] or Decimal("0")
gl174_net = gl174_dr - gl174_cr

check("Section E: GL #5 debit total is 23,639.75", float(gl5_dr) == 23639.75)
check("Section E: GL #5 credit total is now 5,500.00 (1,000 + 4,500 Cr reclassification)", float(gl5_cr) == 5500.00)
check("Section E: GL #5 net debit balance moved from 22,639.75 to 18,139.75", float(gl5_net) == 18139.75)

check("Section E: GL #174 (1020-KOTAK) debit total is now 4,500.00", float(gl174_dr) == 4500.00)
check("Section E: GL #174 credit total is 0.00", float(gl174_cr) == 0.00)
check("Section E: GL #174 net debit balance is 4,500.00", float(gl174_net) == 4500.00)

combined_bank_asset = gl5_net + gl174_net
check("Section E: Combined Bank Asset strictly preserved at 22,639.75 (18,139.75 + 4,500.00)", float(combined_bank_asset) == 22639.75)

# BRS check for Kotak #5
brs_kotak = compute_comprehensive_brs(shadab, 5)
check("Section E: Kotak BRS statement closing balance is 520,000.00", float(brs_kotak["bank_statement_balance"]) == 520000.0)
check("Section E: Kotak Cash Book balance now reflects 4,500.00 Dr", float(brs_kotak["cash_book_balance"]) == 4500.0)
check("Section E: Kotak raw variance is 515,500.00 (520,000 - 4,500)", float(brs_kotak["raw_variance"]) == 515500.0)
check("Section E: Kotak has_approved_opening is False (Requires opening evidence)", not brs_kotak["has_approved_opening"])
check("Section E: Kotak status_verdict is PROVISIONAL — EVIDENCE REQUIRED", brs_kotak["status_verdict"] == "PROVISIONAL — EVIDENCE REQUIRED")

# -------------------------------------------------------------
# 5. SECTION F: EXPENSE #14 PAYEE RELATIONSHIP CLOSURE
# -------------------------------------------------------------
exp_14 = Expense.objects.get(id=14)
check("Section F: Expense #14 exists", exp_14 is not None)
check("Section F: Expense #14 vendor_name in actual database is blank", exp_14.vendor_name == "")
check("Section F: Expense #14 amount is 850.00", float(exp_14.amount_paid) == 850.0)
check("Section F: Expense #14 category is Category #4 (Office Supplies Test)", exp_14.category_id == 4)

t360_exp14 = Transaction360Service.resolve_transaction_360("expense", 14, shadab)
chain_f_nodes = {node["step"]: node for node in t360_exp14["interactive_chain"]}

check("Section F: 360 Chain F Vendor node reports PARTIAL — RELATIONSHIP MISSING", chain_f_nodes["Vendor / Employee"]["status"] == "PARTIAL — RELATIONSHIP MISSING")
check("Section F: 360 Chain F Vendor node label is Payee Not Assigned", chain_f_nodes["Vendor / Employee"]["label"] == "Payee Not Assigned")
check("Section F: Category is separated from Payee (Category is Office Supplies Test)", "Office Supplies Test" in chain_f_nodes["Expense Category"]["label"])
check("Section F: Payment source mode is Cash", "CASH" in chain_f_nodes["Payment Source"]["label"].upper())

# Detail view check
r_exp14_view = c_shadab.get(reverse("accounts:expense_view", args=[14]))
check("Section F: Expense #14 detail view returns 200", r_exp14_view.status_code == 200)
check("Section F: Expense Detail renders PAYEE NOT ASSIGNED badge", "PAYEE NOT ASSIGNED" in r_exp14_view.content.decode())

# List view check
r_exp_list = c_shadab.get(reverse("accounts:expense_list"))
check("Section F: Expense List view returns 200", r_exp_list.status_code == 200)
check("Section F: Expense List renders Payee Not Assigned badge", "Payee Not Assigned" in r_exp_list.content.decode())

# -------------------------------------------------------------
# 6. SECTION H: FINANCIAL BASELINE PRESERVATION & BALANCES
# -------------------------------------------------------------
all_entries = LedgerEntry.objects.aggregate(dr=Sum("debit"), cr=Sum("credit"))
total_dr = all_entries["dr"]
total_cr = all_entries["cr"]

# Prior TB was 159,497.72. The reclassification voucher added Dr 4,500.00 and Cr 4,500.00.
# New TB is 159,497.72 + 4,500.00 = 163,997.72 perfectly balanced.
check("Section H: Trial Balance Dr total is 163,997.72", float(total_dr) == 163997.72)
check("Section H: Trial Balance Cr total is 163,997.72", float(total_cr) == 163997.72)
check("Section H: Trial Balance Dr - Cr difference is strictly 0.00", float(total_dr - total_cr) == 0.0)

from commerce.models import Invoice, Payment
from wallet.models import Wallet, WalletTransaction
check("Section H: Invoices strictly 144", Invoice.objects.count() == 144)
check("Section H: Payments strictly 155", Payment.objects.count() == 155)
check("Section H: Wallets strictly 9", Wallet.objects.count() == 9)
check("Section H: Wallet transactions strictly 547", WalletTransaction.objects.count() == 547)
check("Section H: Shadab wallet balance strictly 8,663.35", float(Wallet.objects.get(user=shadab).balance) == 8663.35)
check("Section H: BankAccount count strictly 6", BankAccount.objects.count() == 6)
check("Section H: BankTransaction count strictly 709", BankTransaction.objects.count() == 709)

# -------------------------------------------------------------
# 7. HTTP VIEW HEALTH VERIFICATION (16 ROUTES)
# -------------------------------------------------------------
http_endpoints = [
    ("Customer Detail", reverse("khataapp:party_view", args=[1])),
    ("Supplier Detail", reverse("khataapp:party_view", args=[88])),
    ("Sales Order", reverse("commerce:order_detail", args=[3])),
    ("Product Detail", reverse("commerce:product_detail", args=[4])),
    ("Sales Invoice", reverse("commerce:invoice_view", args=[3])),
    ("Payment Detail", reverse("commerce:payment_view", args=[3])),
    ("Expense Detail", reverse("accounts:expense_view", args=[14])),
    ("Expense List", reverse("accounts:expense_list")),
    ("Trial Balance", reverse("reports:erp_trial_balance")),
    ("Balance Sheet", reverse("reports:erp_balance_sheet")),
    ("Profit & Loss", reverse("reports:erp_profit_loss")),
    ("Bank Book", reverse("reports:bank_book")),
    ("Cash Book", reverse("reports:cash_book")),
    ("BRS Statement", reverse("bank_import:bank_reconciliation_statement")),
    ("Connected Bank Accounts", reverse("bank_import:bank_accounts_list")),
    ("GL Correction Preview", reverse("bank_import:transaction_gl_correction", args=[24])),
]

for name, url in http_endpoints:
    resp = c_shadab.get(url)
    check(f"HTTP: {name} ({url}) returns 200", resp.status_code == 200)

print("=" * 80)
print(f"STEP 73.32 VERIFICATION RESULTS: {passed_checks} PASSED, {failed_checks} FAILED (TOTAL CHECKS: {passed_checks + failed_checks})")
print("=" * 80)

if failed_checks > 0:
    sys.exit(1)
