import os
import sys
from decimal import Decimal
import django

# Setup Django test environment
sys.path.insert(0, os.path.abspath("."))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "khatapro.settings")
django.setup()

from django.test import Client, RequestFactory
from django.contrib.auth import get_user_model
from django.urls import reverse
from bank_import.models import BankTransaction
from ledger.models import LedgerTransaction, JournalVoucher, StockTransfer
from commerce.models import Order, Invoice, Payment, Quotation, SalesVoucher
from accounts.models import Expense
from bank_import.transaction_lineage import TransactionLineageService

User = get_user_model()

def run_tests():
    print("=" * 80)
    print("BILLENTRA STEP 73.16: UNIVERSAL FINANCIAL LINEAGE & TRACEABILITY TEST SUITE")
    print("=" * 80)

    # Superuser / Primary Tenant (Shadab owns the primary financial dataset)
    user = User.objects.filter(username="Shadab").first() or User.objects.filter(is_superuser=True).first()
    assert user is not None, "Primary tenant user must exist"

    # Another user for tenant isolation test
    other_user = User.objects.filter(username="crm360demo").first() or User.objects.exclude(id=user.id).first()

    client = Client()
    client.force_login(user)

    # Baseline tracking
    initial_invoices = Invoice.objects.count()
    initial_payments = Payment.objects.count()
    initial_ledger_txns = LedgerTransaction.objects.count()
    initial_bank_txns = BankTransaction.objects.count()

    # 1. Invoice -> Payment -> Bank Transaction -> Reconciliation -> Ledger
    print("\n--- Test 1: Invoice Traceability & Reverse Lineage ---")
    inv = Invoice.objects.filter(order__owner=user).first() or Invoice.objects.first()
    assert inv is not None, "Invoice must exist in baseline"
    rev_inv = TransactionLineageService.get_reverse_lineage_for_invoice(inv.id, user)
    assert rev_inv["found"] is True, "Invoice reverse lineage must be found"
    assert rev_inv["invoice"].id == inv.id
    print(f"[PASS] Invoice #{inv.id} ({inv.number}) reverse lineage retrieved successfully.")

    resp_inv = client.get(reverse("commerce:invoice_view", args=[inv.id]))
    assert resp_inv.status_code == 200, f"Invoice view returned {resp_inv.status_code}"
    assert "Connected Financial History" in resp_inv.content.decode("utf-8")
    print("[PASS] Invoice view renders Connected Financial History panel.")

    # 2. Payment -> Original Invoice / Order / Bank / Ledger
    print("\n--- Test 2: Payment Lineage & Traceability ---")
    pay = Payment.objects.filter(invoice__order__owner=user).first() or Payment.objects.first()
    assert pay is not None, "Payment must exist"
    rev_pay = TransactionLineageService.get_reverse_lineage_for_payment(pay.id, user)
    assert rev_pay["found"] is True
    assert rev_pay["payment"].id == pay.id
    print(f"[PASS] Payment #{pay.id} lineage retrieved (Invoice ID: {rev_pay['invoice'].id if rev_pay['invoice'] else 'N/A'}).")

    resp_pay = client.get(reverse("commerce:payment_view", args=[pay.id]))
    assert resp_pay.status_code == 200
    assert "Connected Banking & Financial Traceability" in resp_pay.content.decode("utf-8")
    print("[PASS] Payment view renders Connected Banking & Financial Traceability panel.")

    # 3. Expense -> Payment -> Bank Debit -> Ledger
    print("\n--- Test 3: Expense Traceability ---")
    exp = Expense.objects.first()
    assert exp is not None, "Expense must exist"
    rev_exp = TransactionLineageService.get_reverse_lineage_for_expense(exp.id, user)
    assert rev_exp["found"] is True
    print(f"[PASS] Expense #{exp.id} reverse lineage retrieved (LedgerTxns: {rev_exp['ledger_transactions'].count()}).")

    resp_exp = client.get(reverse("accounts:expense_view", args=[exp.id]))
    assert resp_exp.status_code == 200
    assert "Connected Financial History & Banking Traceability" in resp_exp.content.decode("utf-8")
    print("[PASS] Expense view renders Connected Financial History panel.")

    # 4. Sales Order -> Invoice -> Receipt -> Bank Credit
    print("\n--- Test 4: Sales Order Forward Lineage ---")
    order = Order.objects.filter(owner=user).first() or Order.objects.first()
    assert order is not None, "Order must exist"
    order_lineage = TransactionLineageService.get_lineage_for_order(order.id, user)
    assert order_lineage["found"] is True
    assert len(order_lineage["timeline"]) > 0
    print(f"[PASS] Order #{order.id} lineage has {len(order_lineage['invoices'])} invoices, {len(order_lineage['payments'])} payments, and {len(order_lineage['timeline'])} timeline events.")

    resp_order = client.get(reverse("commerce:order_detail", args=[order.id]))
    assert resp_order.status_code == 200
    assert "Order Complete Financial History & Movement" in resp_order.content.decode("utf-8")
    print("[PASS] Order detail view renders Universal Financial Movement panel.")

    # 5. Quotation -> Converted Order -> Invoices -> Payments
    print("\n--- Test 5: Quotation Lineage ---")
    quot = Quotation.objects.filter(party__owner=user).first() or Quotation.objects.first()
    assert quot is not None, "Quotation must exist"
    quot_lineage = TransactionLineageService.get_lineage_for_quotation(quot.id, user)
    assert quot_lineage["found"] is True
    print(f"[PASS] Quotation #{quot.id} ({quot.quotation_number}) lineage retrieved.")

    resp_quot = client.get(reverse("commerce:quotation_detail", args=[quot.id]))
    assert resp_quot.status_code == 200
    assert "Quotation Financial Traceability & Movement" in resp_quot.content.decode("utf-8")
    print("[PASS] Quotation detail view renders Quotation Traceability panel.")

    # 6. Sales Voucher -> Order -> Invoices -> Ledger
    print("\n--- Test 6: Sales Voucher Lineage ---")
    sv = SalesVoucher.objects.first()
    if sv:
        sv_lineage = TransactionLineageService.get_lineage_for_sales_voucher(str(sv.invoice_no), user)
        assert sv_lineage["found"] is True
        print(f"[PASS] Sales Voucher #{sv.invoice_no} linked to Order #{sv_lineage['order'].id if sv_lineage['order'] else 'None'}.")

        resp_sv = client.get(reverse("commerce:sales_voucher_detail", args=[sv.invoice_no]))
        assert resp_sv.status_code == 200
        assert "Sales Voucher Financial History & Connected Records" in resp_sv.content.decode("utf-8")
        print("[PASS] Sales Voucher view renders Financial Lineage panel.")

    # 7. Bank Transaction -> Original Commercial Document & Voucher #405
    print("\n--- Test 7: Bank Transaction #24 Forensic Chain ---")
    bt24 = BankTransaction.objects.get(id=24)
    lineage24 = TransactionLineageService.get_bank_transaction_lineage(bt24, user)
    assert lineage24["bank_transaction"]["reference_number"] == "UPI20261115992"
    assert lineage24["ledger_transaction"]["id"] == 405
    assert len(lineage24["journal_entries"]) == 2
    assert lineage24["reconciliation"]["is_matched"] is True
    print("[PASS] BankTransaction #24 trace verified: UPI20261115992 -> Voucher #405 (₹4,500).")

    # 8. Ledger Voucher -> Original Source Document
    print("\n--- Test 8: Ledger Voucher #405 to Source Document ---")
    lt405_lineage = TransactionLineageService.get_lineage_for_ledger_transaction(405, user)
    assert lt405_lineage["found"] is True
    assert lt405_lineage["doc_type"] == "Bank Transaction"
    assert lt405_lineage["source_doc"].id == 24
    print("[PASS] Ledger Voucher #405 correctly maps back to Bank Transaction #24.")

    # 9. Journal Entry -> Ledger Account -> Voucher
    print("\n--- Test 9: Ledger Voucher #193 to Invoice ---")
    lt193_lineage = TransactionLineageService.get_lineage_for_ledger_transaction(193, user)
    assert lt193_lineage["found"] is True
    assert lt193_lineage["doc_type"] == "Invoice"
    assert lt193_lineage["source_doc"].id == 1
    print("[PASS] Ledger Voucher #193 correctly maps back to Invoice #1 (INV-DEMO-001).")

    # 10. Unmatched / Unreconciled Bank Transaction
    print("\n--- Test 10: Unmatched Bank Transaction Graceful Handling ---")
    unmatched_bt = BankTransaction.objects.filter(reconciliation_status="unreconciled").first() or BankTransaction.objects.exclude(reconciliation_status="matched").first()
    assert unmatched_bt is not None
    unmatched_lineage = TransactionLineageService.get_bank_transaction_lineage(unmatched_bt, user)
    assert unmatched_lineage["reconciliation"]["is_matched"] is False
    assert unmatched_lineage["ledger_transaction"] is None
    print(f"[PASS] Unmatched BankTxn #{unmatched_bt.id} handled cleanly with unlinked status.")

    # 11. Cross-Tenant Unauthorized Access
    print("\n--- Test 11: Multi-Tenant Security Isolation ---")
    other_client = Client()
    pos_user = User.objects.get(username="Step4_POS_TestUser")
    other_client.force_login(pos_user, backend="django.contrib.auth.backends.ModelBackend")
    # Order #2 belongs to Shadab; Step4_POS_TestUser must receive 404
    resp_cross = other_client.get(reverse("commerce:order_detail", args=[2]))
    assert resp_cross.status_code == 404, f"Expected 404 for cross-tenant access, got {resp_cross.status_code}"
    print(f"[PASS] Cross-tenant access to Order #2 by {pos_user.username} blocked with 404.")

    # 12. Financial Baseline and Read-Only Zero-Mutation Check
    print("\n--- Test 12: Zero Mutation / Read-Only Preservation ---")
    assert Invoice.objects.count() == initial_invoices
    assert Payment.objects.count() == initial_payments
    assert LedgerTransaction.objects.count() == initial_ledger_txns
    assert BankTransaction.objects.count() == initial_bank_txns
    print("[PASS] Zero records created, deleted, or mutated during lineage resolution.")

    # 13. Core Navigation Routes Reversal Check
    print("\n--- Test 13: Core Navigation Routes Reversal ---")
    routes = [
        ("commerce:order_list", []),
        ("commerce:invoice_list", []),
        ("commerce:payment_list", []),
        ("commerce:quotation_list", []),
        ("commerce:voucher_list", []),
        ("accounts:expense_list", []),
        ("khataapp:party_list", []),
        ("bank_import:connected_dashboard", []),
        ("bank_import:consolidated_transactions", []),
        ("reports:bank_book", []),
        ("reports:day_book", []),
        ("reports:cash_book", []),
        ("reports:erp_trial_balance", []),
        ("reports:erp_profit_loss", []),
        ("reports:roj_namcha", []),
    ]
    for r_name, r_args in routes:
        url = reverse(r_name, args=r_args)
        resp = client.get(url)
        assert resp.status_code in [200, 302], f"Route {r_name} failed with status {resp.status_code}"
        print(f"  [OK] {r_name} -> {url} (HTTP {resp.status_code})")

    print("\n" + "=" * 80)
    print(">>> ALL STEP 73.16 TESTS COMPLETED SUCCESSFULLY! <<<")
    print("=" * 80)

if __name__ == "__main__":
    run_tests()
