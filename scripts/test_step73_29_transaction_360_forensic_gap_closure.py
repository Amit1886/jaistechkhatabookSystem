"""
Step 73.29 Forensic Automated Verification Suite — Real Entity Navigation,
Forensic Gap Closure, Configured vs Actual GL Exception Identification,
Accurate Linkages, and Strict Baseline Preservation.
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
print("STARTING STEP 73.29 FORENSIC GAP CLOSURE AUTOMATED VERIFICATION SUITE")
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
# 1. PRODUCT DETAIL INDIVIDUAL NAVIGATION & MODEL MASTER MASTER
# -------------------------------------------------------------
p4 = Product.objects.filter(id=4).first()
check("Section 2: Product #4 exists in database", p4 is not None)
check("Section 2: Product #4 name is Potato Chips", p4 and p4.name == "Potato Chips")
check("Section 2: Product #4 SKU is SELFCO-1-CHIPS", p4 and p4.sku == "SELFCO-1-CHIPS")
check("Section 2: Product #4 price is 20.00", p4 and float(p4.price) == 20.0)
check("Section 2: Product #4 stock quantity is recorded", p4 and p4.stock is not None)

# Detail route verification
p4_url = reverse("commerce:product_detail", args=[4])
check("Section 2: Product #4 detail route is /commerce/products/4/", p4_url == "/commerce/products/4/")

resp_p4 = client.get(p4_url)
check("Section 2: Product #4 detail view returns HTTP 200", resp_p4.status_code == 200)
content_p4 = resp_p4.content.decode()
check("Section 2: Product Detail renders product name", "Potato Chips" in content_p4)
check("Section 2: Product Detail renders SKU", "SELFCO-1-CHIPS" in content_p4)
check("Section 2: Product Detail renders price", "20.00" in content_p4)
check("Section 2: Product Detail renders warehouse distribution tab", "Warehouse Stock" in content_p4)
check("Section 2: Product Detail renders order lines tab", "Orders & Lines" in content_p4)
check("Section 2: Product Detail renders stock movements tab", "Stock Movements & Invoices" in content_p4)
check("Section 2: Product Detail renders inventory valuation", "Total Stock Valuation" in content_p4)
check("Section 2: Product Detail renders Inventory Asset GL Account", "Inventory" in content_p4)
check("Section 2: Product Detail has clickable link to Order #3", "/commerce/orders/3/" in content_p4)
check("Section 2: Product Detail has clickable link to Customer #1", "/app/party/view/1/" in content_p4)
check("Section 2: Product Detail has clickable link to Invoice #3", "/commerce/invoices/3/" in content_p4)

# 360 Product URL is now authoritative detail, NOT catalog
t360_inv3 = Transaction360Service.resolve_transaction_360("invoice", 3, shadab)
prod_entity = t360_inv3.get("entities", {}).get("product")
check("Section 2: 360 Product entity resolved", prod_entity is not None)
check("Section 2: 360 Product entity URL points to individual detail (/commerce/products/4/)", prod_entity and prod_entity.get("url") == "/commerce/products/4/")

# Interactive Chain Node for Product
chain_inv3_nodes = {n["step"]: n for n in t360_inv3["interactive_chain"]}
check("Section 2: Chain Product node points to individual detail (/commerce/products/4/)", chain_inv3_nodes.get("Product Details", {}).get("url") == "/commerce/products/4/")

# -------------------------------------------------------------
# 2. BANK TRANSACTION #24 — CONFIGURED VS ACTUAL GL IDENTITY
# -------------------------------------------------------------
bt_24 = BankTransaction.objects.filter(id=24).first()
check("Section 3: BankTransaction #24 exists", bt_24 is not None)
check("Section 3: BankTransaction #24 account is Kotak #5", bt_24 and bt_24.account_id == 5)
check("Section 3: BankTransaction #24 amount is 4,500.00 Cr", bt_24 and float(bt_24.amount) == 4500.0 and bt_24.transaction_type == "credit")

# Configured GL Account on BankAccount #5
acc_5 = bt_24.account
check("Section 3: BankAccount #5 configured ledger_account_id is 174", acc_5.ledger_account_id == 174)
check("Section 3: BankAccount #5 configured GL code is 1020-KOTAK", acc_5.ledger_account and acc_5.ledger_account.code == "1020-KOTAK")

# Actual LedgerTransaction #405
lt_405 = LedgerTransaction.objects.filter(id=405).first()
check("Section 3: Actual Voucher #405 exists", lt_405 is not None)
check("Section 3: Voucher #405 references BankTransaction #24", lt_405 and lt_405.reference_type == "bank_import.BankTransaction" and lt_405.reference_id == 24)

# Entries in Voucher #405
entries_405 = list(lt_405.entries.all())
check("Section 3: Voucher #405 has exactly 2 ledger entries", len(entries_405) == 2)
entry_1031 = [e for e in entries_405 if e.id == 1031][0]
entry_1032 = [e for e in entries_405 if e.id == 1032][0]
check("Section 3: Entry #1031 debit is 4,500.00", float(entry_1031.debit) == 4500.0)
check("Section 3: Entry #1031 posted account is generic GL #5 (BANK)", entry_1031.account_id == 5 and entry_1031.account.code == "BANK")
check("Section 3: Entry #1032 credit is 4,500.00", float(entry_1032.credit) == 4500.0)
check("Section 3: Entry #1032 posted account is GL #4 (OUTPUT_GST)", entry_1032.account_id == 4)

# Forensic Distinction: Configured (174) != Actual Posted (5)
check("Section 3: Configured GL (174) is NOT equal to Actual Posted GL (5)", acc_5.ledger_account_id != entry_1031.account_id)

# 360 Resolution for Bank Transaction #24
t360_bt24 = Transaction360Service.resolve_transaction_360("bank_transaction", 24, shadab)
chain_d_nodes = {node["step"]: node for node in t360_bt24["interactive_chain"]}

check("Section 3: Chain contains Bank Transaction node", "Bank Transaction" in chain_d_nodes)
check("Section 3: Chain contains Bank Account node", "Bank Account" in chain_d_nodes)
check("Section 3: Chain contains Configured GL Mapping node", "Configured GL Mapping" in chain_d_nodes)
check("Section 3: Configured GL node shows 1020-KOTAK / #174", "1020-KOTAK" in chain_d_nodes["Configured GL Mapping"]["label"])

check("Section 3: Chain contains Actual Voucher node", "Actual Voucher" in chain_d_nodes)
check("Section 3: Actual Voucher node links to Voucher #405", "/ledger/receipt/?reference_type=ledger.LedgerTransaction&reference_id=405" in chain_d_nodes["Actual Voucher"]["url"])

check("Section 3: Chain contains Actual Journal Line node", "Actual Journal Line" in chain_d_nodes)
check("Section 3: Actual Journal Line node reflects Line #1031", "Line #1031" in chain_d_nodes["Actual Journal Line"]["label"])
check("Section 3: Actual Journal Line status displays EXCEPTION — POSTED TO DIFFERENT GL ACCOUNT", chain_d_nodes["Actual Journal Line"]["status"] == "EXCEPTION — POSTED TO DIFFERENT GL ACCOUNT")

check("Section 3: Chain contains Actual GL Posting Account node", "Actual GL Posting Account" in chain_d_nodes)
check("Section 3: Actual GL Posting Account shows BANK - Bank (Account #5)", "BANK" in chain_d_nodes["Actual GL Posting Account"]["label"])
check("Section 3: Actual GL Posting Account status displays EXCEPTION — POSTED TO DIFFERENT GL ACCOUNT", chain_d_nodes["Actual GL Posting Account"]["status"] == "EXCEPTION — POSTED TO DIFFERENT GL ACCOUNT")
check("Section 3: Actual GL Posting Account links to GL #5 statement", chain_d_nodes["Actual GL Posting Account"]["url"] == "/reports/erp/ledger-statement/?account_id=5")

check("Section 3: Chain contains Ledger Statement node", "Ledger Statement" in chain_d_nodes)
check("Section 3: Ledger Statement links to GL #5", chain_d_nodes["Ledger Statement"]["url"] == "/reports/erp/ledger-statement/?account_id=5")

# Historical records preserved (no mutation)
check("Section 3: Historical Voucher #405 entry_1031 remains unmodified on account 5", LedgerEntry.objects.get(id=1031).account_id == 5)

# -------------------------------------------------------------
# 3. COMPLETE GL TO FINANCIAL STATEMENT TRACEABILITY
# -------------------------------------------------------------
check("Section 4: Chain D contains Trial Balance node", "Trial Balance" in chain_d_nodes)
check("Section 4: Trial Balance node contains drill-down anchor (#account-1031)", "#account-1031" in chain_d_nodes["Trial Balance"]["url"])

check("Section 4: Chain D contains Financial Statements node", "Financial Statements" in chain_d_nodes)
check("Section 4: Financial Statements node links to Balance Sheet with anchor (#account-1031)", "balance-sheet/#account-1031" in chain_d_nodes["Financial Statements"]["url"])

res_tb = client.get("/reports/erp/trial-balance/")
check("Section 4: Trial Balance route returns 200", res_tb.status_code == 200)

res_bs = client.get("/reports/erp/balance-sheet/")
check("Section 4: Balance Sheet route returns 200", res_bs.status_code == 200)

res_pnl = client.get("/reports/erp/profit-loss/")
check("Section 4: Profit & Loss route returns 200", res_pnl.status_code == 200)

# -------------------------------------------------------------
# 4. PAYMENT AND RECEIPT SOURCE TRACEABILITY
# -------------------------------------------------------------
t360_pay3 = Transaction360Service.resolve_transaction_360("payment", 3, shadab)
ps_pay3 = t360_pay3.get("payment_source")
check("Section 5: Payment #3 has payment_source resolved", ps_pay3 is not None)
check("Section 5: Payment #3 source_type is Gateway / Online", "Online" in ps_pay3.get("source_type") or "Gateway" in ps_pay3.get("source_type") or "Bank" in ps_pay3.get("source_type"))
check("Section 5: Payment #3 mode is online", ps_pay3.get("mode").lower() == "online")
check("Section 5: Payment #3 counterparty is populated", ps_pay3.get("counterparty") != "")
check("Section 5: Payment #3 reference is populated", ps_pay3.get("reference") != "")

t360_exp14 = Transaction360Service.resolve_transaction_360("expense", 14, shadab)
ps_exp14 = t360_exp14.get("payment_source")
check("Section 5: Expense #14 has payment_source resolved", ps_exp14 is not None)
check("Section 5: Expense #14 source_type is Cash / Petty Cash", "CASH" in ps_exp14.get("source_type").upper())
check("Section 5: Expense #14 mode is cash", ps_exp14.get("mode").lower() == "cash")

ps_bt24 = t360_bt24.get("payment_source")
check("Section 5: Bank Txn #24 has payment_source resolved", ps_bt24 is not None)
check("Section 5: Bank Txn #24 source_type is Bank / Online Gateway", "Bank" in ps_bt24.get("source_type"))
check("Section 5: Bank Txn #24 account is Kotak", "Kotak" in ps_bt24.get("account_name"))

# -------------------------------------------------------------
# 5. WALLET RECHARGE AND SERVICE BILLING CHAIN
# -------------------------------------------------------------
wt_546 = WalletTransaction.objects.filter(id=546).first()
check("Section 6: WalletTransaction #546 exists", wt_546 is not None)
check("Section 6: WalletTransaction #546 entry_type is debit", wt_546 and wt_546.entry_type == "debit")
check("Section 6: WalletTransaction #546 amount is 0.15", wt_546 and float(wt_546.amount) == 0.15)
check("Section 6: WalletTransaction #546 service_code is whatsapp", wt_546 and wt_546.service_code == "whatsapp")

# Trace recharge funding
w_1 = wt_546.wallet
check("Section 6: Wallet #1 exists", w_1 is not None)
check("Section 6: Wallet #1 balance is 8,663.35", float(w_1.balance) == 8663.35)

linked_wro = WalletRechargeOrder.objects.filter(wallet=w_1, status="success").order_by("-id").first()
check("Section 6: Linked successful recharge order exists", linked_wro is not None)
check("Section 6: Recharge order number is populated", linked_wro.order_number.startswith("WREC-"))
check("Section 6: Recharge order gateway is razorpay", linked_wro.gateway_provider == "razorpay")
check("Section 6: Recharge order gateway payment ID exists", linked_wro.gateway_payment_id != "")

t360_wt546 = Transaction360Service.resolve_transaction_360("wallet_transaction", 546, shadab)
chain_e_nodes = {node["step"]: node for node in t360_wt546["interactive_chain"]}

check("Section 6: Chain E contains Wallet Account node", "Wallet Account" in chain_e_nodes)
check("Section 6: Chain E contains Wallet Recharge node", "Wallet Recharge" in chain_e_nodes)
check("Section 6: Wallet Recharge node reflects Order #WREC", "WREC-" in chain_e_nodes["Wallet Recharge"]["label"])
check("Section 6: Wallet Recharge node shows RAZORPAY", "RAZORPAY" in chain_e_nodes["Wallet Recharge"]["sublabel"])
check("Section 6: Chain E contains Service Usage node", "Service Usage" in chain_e_nodes)
check("Section 6: Chain E contains Billing Ledger node", "Billing Ledger" in chain_e_nodes)

# -------------------------------------------------------------
# 6. COMPLETE EXPENSE CHAIN WITH HONEST MISSING LINKS
# -------------------------------------------------------------
exp_14 = Expense.objects.filter(id=14).first()
check("Section 7: Expense #14 exists", exp_14 is not None)
check("Section 7: Expense #14 number is EXP-STEP37-TEST", exp_14.expense_number == "EXP-STEP37-TEST")
check("Section 7: Expense #14 amount_paid is 850.00", float(exp_14.amount_paid) == 850.0)
check("Section 7: Expense #14 category is Category #4", exp_14.category_id == 4)

# Forensic audit of payee: Expense #14 vendor_name is blank in DB
check("Section 7: Expense #14 vendor_name is empty in actual DB", exp_14.vendor_name == "")

chain_f_nodes = {node["step"]: node for node in t360_exp14["interactive_chain"]}
check("Section 7: Chain F contains Expense Record node", "Expense Record" in chain_f_nodes)
check("Section 7: Chain F contains Vendor / Employee node", "Vendor / Employee" in chain_f_nodes)
check("Section 7: Vendor / Employee accurately reports PARTIAL — RELATIONSHIP MISSING", chain_f_nodes["Vendor / Employee"]["status"] == "PARTIAL — RELATIONSHIP MISSING")
check("Section 7: Vendor / Employee node label is Payee Not Assigned", chain_f_nodes["Vendor / Employee"]["label"] == "Payee Not Assigned")
check("Section 7: Chain F contains Expense Category node", "Expense Category" in chain_f_nodes)
check("Section 7: Expense Category node is Category #4 (Office Supplies Test)", "Office Supplies Test" in chain_f_nodes["Expense Category"]["label"])
check("Section 7: Chain F contains Payment Source node", "Payment Source" in chain_f_nodes)
check("Section 7: Chain F contains Cash / Bank Book node", "Cash / Bank Book" in chain_f_nodes)
check("Section 7: Cash / Bank Book links to /reports/cash-book/", chain_f_nodes["Cash / Bank Book"]["url"] == "/reports/cash-book/")

# -------------------------------------------------------------
# 7. COMPLETE CUSTOMER AND SUPPLIER CHAIN
# -------------------------------------------------------------
# Chain A Customer
check("Section 8: Chain A Customer node is Party #1", chain_inv3_nodes.get("Customer / Party", {}).get("url") == "/app/party/view/1/")
check("Section 8: Chain A Order node is Order #3", chain_inv3_nodes.get("Sales Order", {}).get("url") == "/commerce/orders/3/")
check("Section 8: Chain A Invoice node is Invoice #3", chain_inv3_nodes.get("Sales Invoice", {}).get("url") == "/commerce/invoices/3/")
check("Section 8: Chain A Payment node is Payment #3", chain_inv3_nodes.get("Payment Record", {}).get("url") == "/commerce/payments/3/")

# Chain B Supplier
supp_88 = Party.objects.filter(id=88, party_type="supplier").first()
check("Section 8: Supplier #88 exists in database", supp_88 is not None)
check("Section 8: Supplier #88 party_type is strictly supplier", supp_88 and supp_88.party_type == "supplier")

t360_supp88 = Transaction360Service.resolve_transaction_360("party", 88, shadab)
check("Section 8: 360 resolution for Supplier #88 succeeds", t360_supp88.get("found") is True)
check("Section 8: Supplier #88 accurately reports NO TEST DATA for procurement orders", t360_supp88.get("entities", {}).get("order") is None)
check("Section 8: Supplier #88 accurately reports NO TEST DATA for procurement invoices", t360_supp88.get("entities", {}).get("invoice") is None)

# -------------------------------------------------------------
# 8. ALL ENTITY NODES OPEN ACTUAL DETAIL PAGES (NO GENERIC CATALOGS)
# -------------------------------------------------------------
check("Section 9: Product Details opens /commerce/products/4/ (NOT catalog)", chain_inv3_nodes.get("Product Details", {}).get("url") == "/commerce/products/4/")
check("Section 9: Customer Party opens /app/party/view/1/ (NOT list)", chain_inv3_nodes.get("Customer / Party", {}).get("url") == "/app/party/view/1/")
check("Section 9: Sales Order opens /commerce/orders/3/ (NOT list)", chain_inv3_nodes.get("Sales Order", {}).get("url") == "/commerce/orders/3/")
check("Section 9: Sales Invoice opens /commerce/invoices/3/ (NOT list)", chain_inv3_nodes.get("Sales Invoice", {}).get("url") == "/commerce/invoices/3/")
check("Section 9: Payment Record opens /commerce/payments/3/ (NOT list)", chain_inv3_nodes.get("Payment Record", {}).get("url") == "/commerce/payments/3/")
check("Section 9: Expense Record opens /accounts/expenses/14/view/ (NOT list)", chain_f_nodes.get("Expense Record", {}).get("url") == "/accounts/expenses/14/view/")
check("Section 9: Bank Transaction opens /automation/bank-import/transactions/24/lineage/", chain_d_nodes.get("Bank Transaction", {}).get("url") == "/automation/bank-import/transactions/24/lineage/")

# HTTP Status of all Detail endpoints
check("Section 9 HTTP: Customer Detail returns 200", client.get("/app/party/view/1/").status_code == 200)
check("Section 9 HTTP: Sales Order Detail returns 200", client.get("/commerce/orders/3/").status_code == 200)
check("Section 9 HTTP: Product Detail returns 200", client.get("/commerce/products/4/").status_code == 200)
check("Section 9 HTTP: Sales Invoice Detail returns 200", client.get("/commerce/invoices/3/").status_code == 200)
check("Section 9 HTTP: Payment Record Detail returns 200", client.get("/commerce/payments/3/").status_code == 200)
check("Section 9 HTTP: Receipt Voucher returns 200", client.get("/ledger/receipt/?reference_type=commerce.Payment&reference_id=3").status_code == 200)
check("Section 9 HTTP: Journal Voucher #4 returns 200", client.get("/ledger/receipt/?reference_type=ledger.LedgerTransaction&reference_id=4").status_code == 200)
check("Section 9 HTTP: Journal Voucher #405 returns 200", client.get("/ledger/receipt/?reference_type=ledger.LedgerTransaction&reference_id=405").status_code == 200)
check("Section 9 HTTP: Expense Detail returns 200", client.get("/accounts/expenses/14/view/").status_code == 200)
check("Section 9 HTTP: Supplier Detail returns 200", client.get("/app/party/view/88/").status_code == 200)

# -------------------------------------------------------------
# 9. BIDIRECTIONAL FORWARD AND REVERSE AUDIT
# -------------------------------------------------------------
inv3 = Invoice.objects.get(id=3)
pay3 = Payment.objects.get(id=3)
ord3 = Order.objects.get(id=3)
sl1 = StockLedger.objects.get(id=1)

check("Section 10: Invoice #3 forward links to Payment #3", inv3.payments.first().id == pay3.id)
check("Section 10: Payment #3 reverse links to Invoice #3", pay3.invoice_id == inv3.id)
check("Section 10: Invoice #3 reverse links to Order #3", inv3.order_id == ord3.id)
check("Section 10: Order #3 reverse links to Customer #1", ord3.party_id == 1)
check("Section 10: StockLedger #1 links to Invoice #3", sl1.reference_type == "commerce.Invoice" and sl1.reference_id == inv3.id)
check("Section 10: StockLedger #1 links to Product #4", sl1.product_id == 4)

# -------------------------------------------------------------
# 10. TENANT SECURITY AND PERMISSIONS AUDIT
# -------------------------------------------------------------
anon_client = Client()
res_anon = anon_client.get("/transactions/3/360/?type=invoice")
check("Section 11: Anonymous user cannot access Transaction 360 (302 redirect)", res_anon.status_code == 302)

# -------------------------------------------------------------
# 11. STRICT BASELINE PRESERVATION ASSERTIONS
# -------------------------------------------------------------
inv_count = Invoice.objects.count()
pay_count = Payment.objects.count()
wallet_count = Wallet.objects.count()
wt_count = WalletTransaction.objects.count()
shadab_bal = float(w_1.balance)
bank_acc_count = BankAccount.objects.count()
bank_txn_count = BankTransaction.objects.count()
stock_count = StockLedger.objects.count()

le_dr = LedgerEntry.objects.aggregate(s=Sum("debit"))["s"] or 0
le_cr = LedgerEntry.objects.aggregate(s=Sum("credit"))["s"] or 0
tb_diff = abs(le_dr - le_cr)

check("Section 13: Baseline Preservation: Invoices strictly 144", inv_count == 144)
check("Section 13: Baseline Preservation: Payments strictly 155", pay_count == 155)
check("Section 13: Baseline Preservation: Wallets strictly 9", wallet_count == 9)
check("Section 13: Baseline Preservation: Wallet transactions strictly 547", wt_count == 547)
check("Section 13: Baseline Preservation: Shadab wallet balance strictly 8,663.35", shadab_bal == 8663.35)
check("Section 13: Baseline Preservation: BankAccount count strictly 6", bank_acc_count == 6)
check("Section 13: Baseline Preservation: BankTransaction count strictly 709", bank_txn_count == 709)
check("Section 13: Baseline Preservation: StockLedger count strictly 146", stock_count == 146)
check("Section 13: Baseline Preservation: Trial Balance Dr total is 159,497.72", float(le_dr) == 159497.72)
check("Section 13: Baseline Preservation: Trial Balance Cr total is 159,497.72", float(le_cr) == 159497.72)
check("Section 13: Baseline Preservation: Trial Balance Dr - Cr difference is 0.00", float(tb_diff) == 0.0)

print("=" * 80)
print(f"VERIFICATION RESULTS: {passed} PASSED, {failed} FAILED (TOTAL CHECKS: {passed + failed})")
print("=" * 80)

if failed > 0:
    sys.exit(1)
else:
    sys.exit(0)
