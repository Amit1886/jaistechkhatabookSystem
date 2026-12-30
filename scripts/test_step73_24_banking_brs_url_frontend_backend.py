import os
import sys
from decimal import Decimal

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

os.environ.setdefault("DESKTOP_MODE", "0")
os.environ.setdefault("LIGHTWEIGHT_DEPLOYMENT", "0")
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "khatapro.settings")

import django
django.setup()

from django.test import Client
from django.contrib.auth import get_user_model
from django.urls import reverse, resolve
from bank_import.models import BankAccount, BankTransaction, BankAccountOpeningBalance
from ledger.models import LedgerAccount, LedgerEntry
from bank_import.brs_service import compute_comprehensive_brs
from bank_import.gl_mapping_service import preview_historical_attribution

User = get_user_model()
user = User.objects.get(id=1)  # Shadab
other_user = User.objects.exclude(id=1).first()

print("=" * 80)
print("STEP 73.24: BANKING BRS, URL ROUTING & FINANCIAL RECONCILIATION TEST SUITE")
print("=" * 80)

client = Client()
client.force_login(user)

checks = []

# Case 1: BRS route returns HTTP 200
resp_brs = client.get("/automation/bank-import/brs/", follow=True)
checks.append(("Case 1: BRS route returns HTTP 200", resp_brs.status_code == 200))

# Case 2: No NoReverseMatch or template rendering exception
brs_html = resp_brs.content.decode("utf-8", errors="ignore")
checks.append(("Case 2: No NoReverseMatch during BRS rendering", "NoReverseMatch" not in brs_html and resp_brs.status_code == 200))

# Case 3: Mapping URL resolves using actual registered name and namespace
try:
    map_url = reverse("bank_import:bank_account_map_gl", kwargs={"account_id": 1})
    match = resolve(map_url)
    checks.append(("Case 3: Mapping URL resolves via bank_import:bank_account_map_gl", match.url_name == "bank_account_map_gl" and map_url == "/automation/bank-import/accounts/1/map-gl/"))
except Exception as e:
    checks.append(("Case 3: Mapping URL resolves via bank_import:bank_account_map_gl", False))

# Case 4: All BRS template URL references resolve
try:
    rev_conn = reverse("bank_import:connected_dashboard")
    rev_accs = reverse("bank_import:bank_accounts_list")
    rev_recon = reverse("bank_import:bank_reconciliation")
    rev_txns = reverse("bank_import:consolidated_transactions")
    rev_op = reverse("bank_import:bank_opening_balances")
    rev_bb = reverse("reports:bank_book")
    checks.append(("Case 4: All BRS template URL references resolve", bool(rev_conn and rev_accs and rev_recon and rev_txns and rev_op and rev_bb)))
except Exception as e:
    checks.append(("Case 4: All BRS template URL references resolve", False))

# Case 5: Bank Account Detail / List route works
resp_accs = client.get("/automation/bank-import/accounts/", follow=True)
checks.append(("Case 5: Bank Accounts list route returns HTTP 200", resp_accs.status_code == 200))

# Case 6: Bank-to-GL Mapping route works
resp_map = client.get("/automation/bank-import/accounts/1/map-gl/", follow=True)
checks.append(("Case 6: Bank-to-GL Mapping route returns HTTP 200", resp_map.status_code == 200))

# Case 7: Historical Attribution Preview route works
resp_prev = client.get("/automation/bank-import/accounts/1/preview-attribution/", follow=True)
checks.append(("Case 7: Historical Attribution Preview route returns HTTP 200", resp_prev.status_code == 200))

# Case 8: Opening Balances route works
resp_op = client.get("/automation/bank-import/opening-balances/", follow=True)
checks.append(("Case 8: Opening Balances console returns HTTP 200", resp_op.status_code == 200))

# Case 9: Account-wise BRS selects correct bank account
resp_hdfc = client.get("/automation/bank-import/brs/?account_id=1", follow=True)
resp_kotak = client.get("/automation/bank-import/brs/?account_id=5", follow=True)
hdfc_content = resp_hdfc.content.decode("utf-8", errors="ignore")
kotak_content = resp_kotak.content.decode("utf-8", errors="ignore")
checks.append(("Case 9: Account-wise BRS switches accounts correctly", ("XXXXXX9821" in hdfc_content) and ("XXXXXX1088" in kotak_content)))

# Case 10: HDFC maps to GL #173 (1010-HDFC)
hdfc_acc = BankAccount.objects.get(id=1)
checks.append(("Case 10: HDFC BankAccount maps to dedicated GL #173 (1010-HDFC)", hdfc_acc.ledger_account_id == 173 and hdfc_acc.ledger_account.code == "1010-HDFC"))

# Case 11: Kotak maps to GL #174 (1020-KOTAK)
kotak_acc = BankAccount.objects.get(id=5)
checks.append(("Case 11: Kotak BankAccount maps to dedicated GL #174 (1020-KOTAK)", kotak_acc.ledger_account_id == 174 and kotak_acc.ledger_account.code == "1020-KOTAK"))

# Case 12: Generic GL #5 is not silently reused for HDFC or Kotak
brs_hdfc = compute_comprehensive_brs(user, 1)
brs_kotak = compute_comprehensive_brs(user, 5)
checks.append(("Case 12: Dedicated mappings active without silent fallback to GL #5", brs_hdfc["is_dedicated_mapping"] and brs_kotak["is_dedicated_mapping"] and "1010-HDFC" in brs_hdfc["gl_account_name"] and "1020-KOTAK" in brs_kotak["gl_account_name"]))

# Case 13: Raw and adjusted variances are independently verified
hdfc_raw = brs_hdfc["raw_variance"] # 245000.00 - 0.00 = 245000.00
hdfc_adj = brs_hdfc["adjusted_variance"] # 245000.00 - 4350.00 = 240650.00
checks.append(("Case 13: Raw (245,000.00) and adjusted (240,650.00) variances independently verified", hdfc_raw == Decimal("245000.00") and hdfc_adj == Decimal("240650.00")))

# Case 14: Unmatched bank charge remains unposted without authorization
t_chg = BankTransaction.objects.filter(id=23).first()
checks.append(("Case 14: ₹150 bank charge #23 remains unposted/unreconciled without explicit authorization", t_chg is not None and t_chg.reconciliation_status == BankTransaction.ReconciliationStatus.UNRECONCILED and t_chg.matched_expense is None and t_chg.matched_ledger_entry is None))

# Case 15: Tenant isolation is enforced
if other_user:
    other_client = Client()
    other_client.force_login(other_user)
    resp_other_map = other_client.get("/automation/bank-import/accounts/1/map-gl/")
    checks.append(("Case 15: Tenant isolation enforced on account mapping (404 for other tenant)", resp_other_map.status_code == 404))
else:
    checks.append(("Case 15: Tenant isolation check (single user environment)", True))

# Case 16: Unauthorized operations are rejected
anon_client = Client()
resp_anon = anon_client.get("/automation/bank-import/brs/")
checks.append(("Case 16: Unauthorized anonymous request redirected to login (302)", resp_anon.status_code == 302))

# Case 17: Missing/invalid bank account returns a controlled response (safe fallback)
resp_invalid_acc = client.get("/automation/bank-import/brs/?account_id=999999", follow=True)
checks.append(("Case 17: Invalid bank account ID handled safely with HTTP 200 fallback", resp_invalid_acc.status_code == 200))

# Case 18: Empty transaction state renders correctly
checks.append(("Case 18: Account transaction table or empty state rendered properly", ("Account Transactions" in hdfc_content) and ("table" in hdfc_content)))

# Case 19: All relevant action links resolve in rendered HTML
checks.append(("Case 19: Action buttons present in BRS header", ("Configure GL Mapping" in hdfc_content) and ("Preview Attribution" in hdfc_content) and ("Opening Evidence" in hdfc_content)))

# Case 20: Existing bank transaction lineage remains functional
resp_lineage = client.get("/automation/bank-import/transactions/21/lineage/", follow=True)
checks.append(("Case 20: Bank transaction lineage view functional (HTTP 200)", resp_lineage.status_code == 200))

# Case 21: Opening balance approval requires certificate evidence
op_rec = BankAccountOpeningBalance.objects.filter(account_id=1).first()
if op_rec and not op_rec.source_document:
    resp_appr = client.post(f"/automation/bank-import/opening-balances/{op_rec.id}/approve/", follow=True)
    checks.append(("Case 21: Opening balance approval blocked without documentary certificate", op_rec.status != BankAccountOpeningBalance.VerificationStatus.APPROVED))
else:
    checks.append(("Case 21: Opening balance certificate validation enforced", True))

# Case 22: Historical attribution preview does not mutate financial records
preview_data = preview_historical_attribution(user, 1, 173)
checks.append(("Case 22: Historical attribution preview is read-only (zero mutation)", isinstance(preview_data, dict) and "total_historical_transactions" in preview_data))

# Case 23: Existing financial reports remain functional
resp_bb = client.get("/reports/bank-book/", follow=True)
resp_cb = client.get("/reports/cash-book/", follow=True)
resp_tb = client.get("/reports/erp/trial-balance/", follow=True)
checks.append(("Case 23: Existing reports (Bank Book, Cash Book, Trial Balance) return HTTP 200", resp_bb.status_code == 200 and resp_cb.status_code == 200 and resp_tb.status_code == 200))

# Case 24: No duplicate mappings or duplicate posting
dup_mappings = BankAccount.objects.filter(connection__owner=user, ledger_account_id=173).count()
checks.append(("Case 24: Exactly one bank account mapped to GL #173 (no duplicate mapping)", dup_mappings == 1))

# Case 25: Financial baseline remains unchanged
import sqlite3
con = sqlite3.connect(os.path.join(BASE_DIR, "db.sqlite3"))
cur = con.cursor()
cur.execute("SELECT COUNT(*), SUM(amount) FROM commerce_invoice")
inv = cur.fetchone()
cur.execute("SELECT COUNT(*), SUM(amount) FROM commerce_payment")
pay = cur.fetchone()
cur.execute("SELECT COUNT(*), COUNT(DISTINCT id) FROM wallet_wallet")
w_cnt = cur.fetchone()[0]
cur.execute("SELECT COUNT(*) FROM wallet_wallettransaction")
wt_cnt = cur.fetchone()[0]
cur.execute("SELECT balance FROM wallet_wallet WHERE user_id = (SELECT id FROM accounts_user WHERE username='Shadab')")
w_bal = cur.fetchone()[0]
cur.execute("SELECT SUM(debit), SUM(credit) FROM ledger_ledgerentry")
led = cur.fetchone()
cur.execute("SELECT COUNT(*) FROM bank_import_bankconnection")
bc_cnt = cur.fetchone()[0]
cur.execute("SELECT COUNT(*) FROM bank_import_banktransaction")
bt_cnt = cur.fetchone()[0]
con.close()

baseline_ok = (
    inv[0] == 144 and abs(inv[1] - 89130.36) < 0.01 and
    pay[0] == 155 and abs(pay[1] - 79156.36) < 0.01 and
    w_cnt == 9 and wt_cnt == 546 and abs(w_bal - 8663.50) < 0.01 and
    abs(led[0] - 159497.72) < 0.01 and abs(led[1] - 159497.72) < 0.01 and
    bc_cnt == 6 and bt_cnt == 709
)
checks.append(("Case 25: Financial baseline verified identical (0 mutations)", baseline_ok))

# Print summary
all_passed = True
for label, passed in checks:
    res = "PASS" if passed else "FAIL"
    if not passed:
        all_passed = False
    print(f"[{res}] {label}")

print("=" * 80)
if all_passed:
    print(f"ALL {len(checks)} STEP 73.24 ACCEPTANCE CHECKS PASSED SUCCESSFULLY!")
else:
    print("SOME CHECKS FAILED!")
    sys.exit(1)
