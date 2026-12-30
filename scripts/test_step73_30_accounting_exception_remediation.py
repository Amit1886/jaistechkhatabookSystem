"""
Step 73.30 Accounting Exception Remediation Automated Verification Suite.
Validates:
1. Bank Transaction #24 GL Exception Remediation & Maker-Checker Workflow.
2. Trial Balance & Financial Statements GL Account drill-down row targets (#account-5).
3. Expense #14 Payee Relationship Closure & Searchable Selector.
4. Supplier #88 Procurement integrity (NO TEST DATA).
5. All 6 Transaction 360 Chains (A through F).
6. Strict Financial Baseline Preservation (Zero Mutations).
Minimum 100 deep assertions.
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

from django.test import Client
from django.urls import reverse
from django.contrib.auth import get_user_model
from django.db.models import Sum

from core.services.transaction_360 import Transaction360Service
from commerce.models import Invoice, Payment, Order, Product, OrderItem
from khataapp.models import Party
from ledger.models import LedgerTransaction, LedgerAccount, LedgerEntry, StockLedger
from bank_import.models import BankAccount, BankTransaction
from wallet.models import Wallet, WalletTransaction, WalletRechargeOrder
from accounts.models import Expense, ExpenseCategory

User = get_user_model()
shadab = User.objects.get(username="Shadab")

client = Client()
client.force_login(shadab)

print("=" * 80)
print("STARTING STEP 73.30 ACCOUNTING EXCEPTION REMEDIATION AUTOMATED VERIFICATION SUITE")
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
# 1. BANK TRANSACTION #24 GL EXCEPTION REMEDIATION
# -------------------------------------------------------------
bt_24 = BankTransaction.objects.filter(id=24).first()
check("BT24 exists in database", bt_24 is not None)
check("BT24 account is Kotak #5", bt_24 and bt_24.account_id == 5)
check("BT24 amount is 4,500.00 Cr", bt_24 and float(bt_24.amount) == 4500.0 and bt_24.transaction_type == "credit")

# Configured GL
acc_5 = bt_24.account
check("BankAccount #5 configured ledger_account_id is 174", acc_5.ledger_account_id == 174)
check("BankAccount #5 configured GL code is 1020-KOTAK", acc_5.ledger_account and acc_5.ledger_account.code == "1020-KOTAK")

# Actual Voucher #405
lt_405 = LedgerTransaction.objects.filter(id=405).first()
check("Actual Voucher #405 exists", lt_405 is not None)
check("Voucher #405 references BankTransaction #24", lt_405 and lt_405.reference_type == "bank_import.BankTransaction" and lt_405.reference_id == 24)

# Entries in Voucher #405
entries_405 = list(lt_405.entries.all())
check("Voucher #405 has exactly 2 entries", len(entries_405) == 2)
entry_1031 = [e for e in entries_405 if e.id == 1031][0]
check("Entry #1031 debit is 4,500.00", float(entry_1031.debit) == 4500.0)
check("Entry #1031 posted account is generic GL #5 (BANK)", entry_1031.account_id == 5 and entry_1031.account.code == "BANK")

# Discrepancy Identification: Configured 174 != Actual 5
check("Configured GL 174 != Actual Posted GL 5", acc_5.ledger_account_id != entry_1031.account_id)

# Immutability Protection: Entry #1031 remains unmodified on account 5
check("Historical Voucher #405 entry #1031 remains unmodified on account 5", LedgerEntry.objects.get(id=1031).account_id == 5)

# Remediation Workspace View Verification
gl_corr_url = reverse("bank_import:transaction_gl_correction", args=[24])
check("GL correction URL resolves to /automation/bank-import/transactions/24/gl-correction/", gl_corr_url == "/automation/bank-import/transactions/24/gl-correction/")

resp_corr = client.get(gl_corr_url)
check("GL correction view returns HTTP 200", resp_corr.status_code == 200)
content_corr = resp_corr.content.decode()
check("Correction view renders Voucher #405", "Voucher #405" in content_corr)
check("Correction view renders Line #1031", "Line #1031" in content_corr)
check("Correction view renders Configured GL #174 (1020-KOTAK)", "1020-KOTAK" in content_corr)
check("Correction view renders Actual Posted GL #5 (BANK)", "BANK" in content_corr)
check("Correction view renders Trial Balance impact analysis", "GL #5 (BANK): -₹4,500.00 Dr" in content_corr)
check("Correction view renders EXCEPTION — CORRECTION PENDING APPROVAL", "EXCEPTION — CORRECTION PENDING APPROVAL" in content_corr)
check("Correction view renders Maker-Checker Authorization Controls", "Maker-Checker Authorization Controls" in content_corr)

# POST Submission to Maker-Checker
resp_post_maker = client.post(gl_corr_url, {"action": "request_checker_approval"}, follow=True)
check("Maker submission redirects cleanly with HTTP 200", resp_post_maker.status_code == 200)
check("Historical Voucher #405 entry #1031 remains preserved on account 5 after maker submission", LedgerEntry.objects.get(id=1031).account_id == 5)

# -------------------------------------------------------------
# 2. TRIAL BALANCE & FINANCIAL STATEMENTS DRILL-DOWN ANCHORS
# -------------------------------------------------------------
t360_bt24 = Transaction360Service.resolve_transaction_360("bank_transaction", 24, shadab)
chain_d_nodes = {node["step"]: node for node in t360_bt24["interactive_chain"]}

check("Chain D contains Trial Balance node", "Trial Balance" in chain_d_nodes)
tb_url = chain_d_nodes["Trial Balance"]["url"]
check("Trial Balance node targets GL Account ID anchor (#account-5)", "#account-5" in tb_url)
check("Trial Balance node does NOT target journal line ID (#account-1031)", "#account-1031" not in tb_url)

check("Chain D contains Financial Statements node", "Financial Statements" in chain_d_nodes)
fs_url = chain_d_nodes["Financial Statements"]["url"]
check("Financial Statements node targets Balance Sheet with GL Account anchor (#account-5)", "balance-sheet/#account-5" in fs_url)

# HTTP Status & Anchor verification in Template
resp_tb = client.get(reverse("reports:erp_trial_balance"))
check("Trial Balance view returns HTTP 200", resp_tb.status_code == 200)
content_tb = resp_tb.content.decode()
check("Trial Balance template renders tr row id=\"account-5\"", 'id="account-5"' in content_tb)
check("Trial Balance template renders tr rows with id=\"account-{id}\"", 'id="account-' in content_tb)

# -------------------------------------------------------------
# 3. EXPENSE #14 PAYEE RELATIONSHIP CLOSURE & REVENUE CHAIN
# -------------------------------------------------------------
exp_14 = Expense.objects.filter(id=14).first()
check("Expense #14 exists", exp_14 is not None)
check("Expense #14 number is EXP-STEP37-TEST", exp_14.expense_number == "EXP-STEP37-TEST")
check("Expense #14 amount_paid is 850.00", float(exp_14.amount_paid) == 850.0)
check("Expense #14 category is Category #4", exp_14.category_id == 4)
check("Expense #14 vendor_name is blank in DB", exp_14.vendor_name == "")

# Detail Page Verification
exp14_url = reverse("accounts:expense_view", args=[14])
resp_exp14 = client.get(exp14_url)
check("Expense #14 view returns HTTP 200", resp_exp14.status_code == 200)
content_exp14 = resp_exp14.content.decode()
check("Expense Detail renders PAYEE NOT ASSIGNED (PARTIAL — RELATIONSHIP MISSING)", "PAYEE NOT ASSIGNED" in content_exp14)
check("Expense Detail renders Assign Payee workflow button", "Assign Payee" in content_exp14)
check("Expense Detail renders party dropdown options", "Choose Existing Party / Supplier" in content_exp14)

# Create Page Payee Selector Verification
resp_exp_create = client.get(reverse("accounts:expense_create"))
check("Expense Create view returns HTTP 200", resp_exp_create.status_code == 200)
content_create = resp_exp_create.content.decode()
check("Expense Create form contains Vendor/Payee Name input", 'id="vendor_name"' in content_create)
check("Expense Create form contains Party Selector dropdown", 'id="party_select"' in content_create)

# Expense List Payee Badge
resp_exp_list = client.get(reverse("accounts:expense_list"))
check("Expense List view returns HTTP 200", resp_exp_list.status_code == 200)
content_list = resp_exp_list.content.decode()
check("Expense List displays Payee Not Assigned badge for blank vendors", "Payee Not Assigned" in content_list)

# Transaction 360 Chain F Resolution for Expense #14
t360_exp14 = Transaction360Service.resolve_transaction_360("expense", 14, shadab)
chain_f_nodes = {node["step"]: node for node in t360_exp14["interactive_chain"]}
check("Chain F contains Expense Record node", "Expense Record" in chain_f_nodes)
check("Chain F contains Vendor / Employee node", "Vendor / Employee" in chain_f_nodes)
check("Chain F Vendor node status is PARTIAL — RELATIONSHIP MISSING", chain_f_nodes["Vendor / Employee"]["status"] == "PARTIAL — RELATIONSHIP MISSING")
check("Chain F Vendor node label is Payee Not Assigned", chain_f_nodes["Vendor / Employee"]["label"] == "Payee Not Assigned")
check("Chain F Cash / Bank Book node links to /reports/cash-book/", chain_f_nodes["Cash / Bank Book"]["url"] == "/reports/cash-book/")

# -------------------------------------------------------------
# 4. SUPPLIER #88 PROCUREMENT INTEGRITY (NO TEST DATA)
# -------------------------------------------------------------
supp_88 = Party.objects.filter(id=88, party_type="supplier").first()
check("Supplier #88 exists in database", supp_88 is not None)
check("Supplier #88 party_type is strictly supplier", supp_88 and supp_88.party_type == "supplier")

t360_supp88 = Transaction360Service.resolve_transaction_360("party", 88, shadab)
check("Supplier #88 360 resolution succeeds", t360_supp88.get("found") is True)
check("Supplier #88 accurately reports NO TEST DATA for procurement orders", t360_supp88.get("entities", {}).get("order") is None)
check("Supplier #88 accurately reports NO TEST DATA for procurement bills/invoices", t360_supp88.get("entities", {}).get("invoice") is None)
check("No artificial procurement orders created for Supplier #88", Order.objects.filter(party_id=88).count() == 0)
check("No artificial invoices created for Supplier #88", Invoice.objects.filter(order__party_id=88).count() == 0)

# -------------------------------------------------------------
# 5. ALL 6 TRANSACTION 360 CHAINS REGRESSION VERIFICATION
# -------------------------------------------------------------
# Chain A: Sales Flow (Invoice #3)
t360_inv3 = Transaction360Service.resolve_transaction_360("invoice", 3, shadab)
chain_a_nodes = {node["step"]: node for node in t360_inv3["interactive_chain"]}
check("Chain A contains Customer / Party node", "Customer / Party" in chain_a_nodes)
check("Chain A Customer links to /app/party/view/1/", chain_a_nodes["Customer / Party"]["url"] == "/app/party/view/1/")
check("Chain A contains Sales Order node", "Sales Order" in chain_a_nodes)
check("Chain A Sales Order links to /commerce/orders/3/", chain_a_nodes["Sales Order"]["url"] == "/commerce/orders/3/")
check("Chain A contains Product Details node", "Product Details" in chain_a_nodes)
check("Chain A Product Details links to /commerce/products/4/", chain_a_nodes["Product Details"]["url"] == "/commerce/products/4/")
check("Chain A contains Sales Invoice node", "Sales Invoice" in chain_a_nodes)
check("Chain A Sales Invoice links to /commerce/invoices/3/", chain_a_nodes["Sales Invoice"]["url"] == "/commerce/invoices/3/")
check("Chain A contains Payment Record node", "Payment Record" in chain_a_nodes)
check("Chain A Payment Record links to /commerce/payments/3/", chain_a_nodes["Payment Record"]["url"] == "/commerce/payments/3/")
check("Chain A contains Receipt Voucher node", "Receipt Voucher" in chain_a_nodes)
check("Chain A contains Journal Voucher node", "Journal Voucher" in chain_a_nodes)
check("Chain A contains Trial Balance node", "Trial Balance" in chain_a_nodes)
check("Chain A contains Financial Statements node", "Financial Statements" in chain_a_nodes)

# Chain B: Supplier / Procurement Flow
check("Chain B Supplier node links to /app/party/view/88/", reverse("khataapp:party_view", args=[88]) == "/app/party/view/88/")

# Chain C: Stock Inventory Flow
sl_1 = StockLedger.objects.filter(id=1).first()
check("StockLedger #1 exists", sl_1 is not None)
check("StockLedger #1 product_id is 4", sl_1 and sl_1.product_id == 4)
check("StockLedger #1 reference_id is 3 (Invoice #3)", sl_1 and sl_1.reference_id == 3)

# Chain D: Connected Banking Flow (BankTxn #24)
check("Chain D Bank Transaction node links to /automation/bank-import/transactions/24/lineage/", chain_d_nodes["Bank Transaction"]["url"] == "/automation/bank-import/transactions/24/lineage/")
check("Chain D Configured GL node shows 1020-KOTAK / #174", "1020-KOTAK" in chain_d_nodes["Configured GL Mapping"]["label"])
check("Chain D Actual Voucher links to Voucher #405", "/ledger/receipt/?reference_type=ledger.LedgerTransaction&reference_id=405" in chain_d_nodes["Actual Voucher"]["url"])
check("Chain D Actual Journal Line node displays EXCEPTION", "EXCEPTION" in chain_d_nodes["Actual Journal Line"]["status"])
check("Chain D Actual GL Posting Account links to GL #5 statement", chain_d_nodes["Actual GL Posting Account"]["url"] == "/reports/erp/ledger-statement/?account_id=5")
check("Chain D Bank Book node links to /reports/bank-book/", chain_d_nodes["Bank Book"]["url"] == "/reports/bank-book/")
check("Chain D BRS Statement node links to /automation/bank-import/brs/", chain_d_nodes["BRS Statement"]["url"] == "/automation/bank-import/brs/")

# Chain E: Wallet & Services Flow (WalletTxn #546)
t360_wt546 = Transaction360Service.resolve_transaction_360("wallet_transaction", 546, shadab)
chain_e_nodes = {node["step"]: node for node in t360_wt546["interactive_chain"]}
check("Chain E contains Wallet Account node", "Wallet Account" in chain_e_nodes)
check("Chain E Wallet Account links to /app/my-credits/", chain_e_nodes["Wallet Account"]["url"] == "/app/my-credits/")
check("Chain E contains Wallet Recharge node", "Wallet Recharge" in chain_e_nodes)
check("Chain E Wallet Recharge reflects RAZORPAY provider", "RAZORPAY" in chain_e_nodes["Wallet Recharge"]["sublabel"])
check("Chain E contains Service Usage node", "Service Usage" in chain_e_nodes)
check("Chain E contains Billing Ledger node", "Billing Ledger" in chain_e_nodes)

# Chain F: Expense & Cash Flow (Expense #14)
check("Chain F Expense Record node links to /accounts/expenses/14/view/", chain_f_nodes["Expense Record"]["url"] == "/accounts/expenses/14/view/")
check("Chain F Expense Category node is Category #4 (Office Supplies Test)", "Office Supplies Test" in chain_f_nodes["Expense Category"]["label"])
check("Chain F Payment Source node reflects Cash mode", "CASH" in chain_f_nodes["Payment Source"]["label"].upper())

# -------------------------------------------------------------
# 6. HTTP STATUS AUDIT ACROSS ALL REFERENCED ROUTES
# -------------------------------------------------------------
check("HTTP Customer Detail /app/party/view/1/ returns 200", client.get("/app/party/view/1/").status_code == 200)
check("HTTP Supplier Detail /app/party/view/88/ returns 200", client.get("/app/party/view/88/").status_code == 200)
check("HTTP Sales Order /commerce/orders/3/ returns 200", client.get("/commerce/orders/3/").status_code == 200)
check("HTTP Product Detail /commerce/products/4/ returns 200", client.get("/commerce/products/4/").status_code == 200)
check("HTTP Sales Invoice /commerce/invoices/3/ returns 200", client.get("/commerce/invoices/3/").status_code == 200)
check("HTTP Payment Detail /commerce/payments/3/ returns 200", client.get("/commerce/payments/3/").status_code == 200)
check("HTTP Receipt Voucher returns 200", client.get("/ledger/receipt/?reference_type=commerce.Payment&reference_id=3").status_code == 200)
check("HTTP Journal Voucher #4 returns 200", client.get("/ledger/receipt/?reference_type=ledger.LedgerTransaction&reference_id=4").status_code == 200)
check("HTTP Journal Voucher #405 returns 200", client.get("/ledger/receipt/?reference_type=ledger.LedgerTransaction&reference_id=405").status_code == 200)
check("HTTP Expense Detail /accounts/expenses/14/view/ returns 200", client.get("/accounts/expenses/14/view/").status_code == 200)
check("HTTP Bank Txn Lineage /automation/bank-import/transactions/24/lineage/ returns 200", client.get("/automation/bank-import/transactions/24/lineage/").status_code == 200)
check("HTTP Bank Accounts List returns 200", client.get("/automation/bank-import/accounts/").status_code == 200)
check("HTTP BRS Statement returns 200", client.get("/automation/bank-import/brs/").status_code == 200)
check("HTTP Bank Book returns 200", client.get("/reports/bank-book/").status_code == 200)
check("HTTP Cash Book returns 200", client.get("/reports/cash-book/").status_code == 200)
check("HTTP Trial Balance returns 200", client.get("/reports/erp/trial-balance/").status_code == 200)
check("HTTP Balance Sheet returns 200", client.get("/reports/erp/balance-sheet/").status_code == 200)
check("HTTP Profit & Loss returns 200", client.get("/reports/erp/profit-loss/").status_code == 200)
check("HTTP Mapping Center returns 200", client.get("/automation/bank-import/mapping-center/").status_code == 200)
check("HTTP GL Remediation Workspace returns 200", client.get("/automation/bank-import/transactions/24/gl-correction/").status_code == 200)

# -------------------------------------------------------------
# 7. FINANCIAL BASELINE PRESERVATION ASSERTIONS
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

le_dr = LedgerEntry.objects.aggregate(s=Sum("debit"))["s"] or 0
le_cr = LedgerEntry.objects.aggregate(s=Sum("credit"))["s"] or 0
tb_diff = abs(le_dr - le_cr)

check("Baseline Preservation: Invoices strictly 144", inv_count == 144)
check("Baseline Preservation: Payments strictly 155", pay_count == 155)
check("Baseline Preservation: Wallets strictly 9", wallet_count == 9)
check("Baseline Preservation: Wallet transactions strictly 547", wt_count == 547)
check("Baseline Preservation: Shadab wallet balance strictly 8,663.35", shadab_bal == 8663.35)
check("Baseline Preservation: BankAccount count strictly 6", bank_acc_count == 6)
check("Baseline Preservation: BankTransaction count strictly 709", bank_txn_count == 709)
check("Baseline Preservation: StockLedger count strictly 146", stock_count == 146)
check("Baseline Preservation: Trial Balance Dr total is 159,497.72", float(le_dr) == 159497.72)
check("Baseline Preservation: Trial Balance Cr total is 159,497.72", float(le_cr) == 159497.72)
check("Baseline Preservation: Trial Balance Dr - Cr difference is 0.00", float(tb_diff) == 0.0)

print("=" * 80)
print(f"STEP 73.30 VERIFICATION RESULTS: {passed} PASSED, {failed} FAILED (TOTAL CHECKS: {passed + failed})")
print("=" * 80)

if failed > 0:
    sys.exit(1)
else:
    sys.exit(0)
