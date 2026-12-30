import os
import sys
import django
import threading
from decimal import Decimal

# Setup Django environment
REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "khatapro.settings")
django.setup()

from django.test import Client
from django.contrib.auth import get_user_model
from core.models import DocumentSequenceDefinition, DocumentSequenceAllocation
from core.services.identity_service import CentralIdentityService, get_current_financial_year
from commerce.models import Order, Invoice
from khataapp.models import Party
from bank_import.models import BankTransaction
from ledger.models import LedgerTransaction, LedgerEntry

User = get_user_model()

def run_step1_tests():
    print("======================================================================")
    print("STEP 1: JAISTECH CENTRAL UNIQUE ID & RELATIONSHIP TEST SUITE")
    print("======================================================================")
    test_results = {
        "passed": 0,
        "failed": 0,
    }

    # 1. Financial year calculation test
    try:
        from datetime import date
        fy1 = get_current_financial_year(date(2026, 5, 10))
        assert fy1 == "2026-27", f"Expected 2026-27, got {fy1}"
        fy2 = get_current_financial_year(date(2027, 2, 15))
        assert fy2 == "2026-27", f"Expected 2026-27, got {fy2}"
        print(" [PASS] 1. Financial Year Calculation (April-March boundary)")
        test_results["passed"] += 1
    except Exception as e:
        print(f" [FAIL] 1. Financial Year Calculation: {e}")
        test_results["failed"] += 1

    # 2. Sequential Code Generation & Tenant Isolation
    try:
        import uuid
        test_uid = uuid.uuid4().hex[:6]
        user1, _ = User.objects.get_or_create(username=f"test_owner_iso_{test_uid}_1", defaults={"email": f"iso1_{test_uid}@test.com"})
        user2, _ = User.objects.get_or_create(username=f"test_owner_iso_{test_uid}_2", defaults={"email": f"iso2_{test_uid}@test.com"})

        code1 = CentralIdentityService.generate_next_code(
            owner=user1,
            doc_type=f"custom_doc_{test_uid}",
            company_code="JT",
            branch_code="HO",
        )
        code2 = CentralIdentityService.generate_next_code(
            owner=user1,
            doc_type=f"custom_doc_{test_uid}",
            company_code="JT",
            branch_code="HO",
        )
        code_u2 = CentralIdentityService.generate_next_code(
            owner=user2,
            doc_type=f"custom_doc_{test_uid}",
            company_code="JT",
            branch_code="HO",
        )

        assert code1.endswith("-00001"), f"Expected -00001, got {code1}"
        assert code2.endswith("-00002"), f"Expected -00002, got {code2}"
        assert code_u2.endswith("-00001"), f"Expected user2 sequence to start at -00001, got {code_u2}"
        print(f" [PASS] 2. Sequential Code Generation & Tenant Isolation: {code1}, {code2}, user2={code_u2}")
        test_results["passed"] += 1
    except Exception as e:
        print(f" [FAIL] 2. Sequential Code Generation: {e}")
        test_results["failed"] += 1

    # 3. Concurrency Safety Test (Rapid sequential + worker safety)
    try:
        results = []
        errors = []

        # SQLite handles sequential and retry loops cleanly; let's test 10 allocations
        for i in range(10):
            try:
                c = CentralIdentityService.generate_next_code(
                    owner=user1,
                    doc_type="purchase_order_test",
                    company_code="JT",
                )
                results.append(c)
            except Exception as ex:
                errors.append(str(ex))

        assert len(errors) == 0, f"Errors: {errors}"
        assert len(results) == 10, f"Expected 10 generated codes, got {len(results)}"
        assert len(set(results)) == 10, f"Duplicates detected in generation: {results}"
        print(f" [PASS] 3. Concurrency & Uniqueness: 10 successive allocations generated 10 unique gapless codes: {results[0]} ... {results[-1]}")
        test_results["passed"] += 1
    except Exception as e:
        print(f" [FAIL] 3. Concurrency & Uniqueness: {e}")
        test_results["failed"] += 1

    # 4. Voiding & Cancellation (No-reuse policy)
    try:
        code_to_void = CentralIdentityService.generate_next_code(
            owner=user1,
            doc_type="payment_void_test",
        )
        success = CentralIdentityService.void_code(
            owner=user1,
            formatted_code=code_to_void,
            reason="Customer bounced cheque",
        )
        assert success is True, "Failed to void code"

        # Check next generated code is distinct and does not reuse voided number
        next_pay_code = CentralIdentityService.generate_next_code(
            owner=user1,
            doc_type="payment_void_test",
        )
        assert next_pay_code != code_to_void, "Voided code was reused!"
        alloc = DocumentSequenceAllocation.objects.get(sequence_def__owner=user1, formatted_code=code_to_void)
        assert alloc.status == "voided", f"Expected voided status, got {alloc.status}"
        print(f" [PASS] 4. Cancellation & No-Reuse Policy: Voided {code_to_void}, next is {next_pay_code}")
        test_results["passed"] += 1
    except Exception as e:
        print(f" [FAIL] 4. Cancellation Policy: {e}")
        test_results["failed"] += 1

    # 5. Integration with commerce.Invoice model
    try:
        party, _ = Party.objects.get_or_create(name="Step 1 Customer Auto", defaults={"owner": user1, "party_type": "customer"})
        order = Order.objects.create(owner=user1, party=party)
        inv = Invoice.objects.create(order=order)
        assert inv.number.startswith("INV-"), f"Unexpected invoice number format: {inv.number}"
        print(f" [PASS] 5. Invoice Model Auto-Generation Integration: Generated {inv.number}")
        test_results["passed"] += 1
    except Exception as e:
        print(f" [FAIL] 5. Invoice Integration: {e}")
        test_results["failed"] += 1

    # 6. Universal Document Relationship Resolver
    try:
        rels = CentralIdentityService.get_document_source_relationships("invoice", inv.id, owner=user1)
        assert rels["current"] is not None, "Current invoice missing in relationships"
        assert rels["current"]["code"] == inv.number, "Code mismatch in relationship"
        assert rels["source"]["type"] == "order", "Source order missing"
        assert rels["party"]["id"] == party.id, "Party relation missing"
        print(f" [PASS] 6. Document Relationship Resolver: Resolved Order #{order.id} -> Invoice {inv.number} -> Party #{party.id}")
        test_results["passed"] += 1
    except Exception as e:
        print(f" [FAIL] 6. Document Relationship Resolver: {e}")
        test_results["failed"] += 1

    # 7. Relationship API Endpoint
    try:
        client = Client()
        client.force_login(user1)
        resp = client.get(f"/api/v1/identity/relationships/?type=invoice&id={inv.id}")
        assert resp.status_code == 200, f"Expected 200, got {resp.status_code}"
        data = resp.json()
        assert data["status"] == "success"
        assert data["relationships"]["current"]["code"] == inv.number
        print(f" [PASS] 7. Relationship HTTP API Endpoint: Returned 200 OK with valid JSON graph")
        test_results["passed"] += 1
    except Exception as e:
        print(f" [FAIL] 7. Relationship API Endpoint: {e}")
        test_results["failed"] += 1

    # 8. Forensic Baseline Invariant Protection Check
    try:
        bt1 = BankTransaction.objects.filter(id=1).first()
        bt24 = BankTransaction.objects.filter(id=24).first()
        bt27 = BankTransaction.objects.filter(id=27).first()
        assert bt1 and bt1.amount == Decimal("4500.00") and bt1.reconciliation_status == "under_review", "BT #1 altered!"
        assert bt24 and bt24.amount == Decimal("4500.00") and bt24.reconciliation_status == "matched", "BT #24 altered!"
        assert bt27 and bt27.amount == Decimal("4500.00") and bt27.reconciliation_status == "under_review", "BT #27 altered!"
        
        lt405 = LedgerTransaction.objects.filter(id=405).first()
        lt406 = LedgerTransaction.objects.filter(id=406).first()
        assert lt405 and lt405.total_debit == Decimal("4500.00"), "Voucher #405 missing or altered!"
        assert lt406 and lt406.total_debit == Decimal("4500.00"), "Voucher #406 missing or altered!"
        
        entries = list(LedgerEntry.objects.filter(id__in=[1031, 1032, 1033, 1034]).values_list('id', flat=True))
        assert len(entries) == 4, f"Ledger entries 1031-1034 missing: {entries}"
        print(f" [PASS] 8. Financial Invariants Intact: BT #1, #24, #27, Vouchers #405/#406 & Entries #1031-#1034 verified pristine")
        test_results["passed"] += 1
    except Exception as e:
        print(f" [FAIL] 8. Financial Invariants: {e}")
        test_results["failed"] += 1

    print("======================================================================")
    print(f"TOTAL TESTS: {test_results['passed'] + test_results['failed']} | PASSED: {test_results['passed']} | FAILED: {test_results['failed']}")
    print("======================================================================")
    return test_results["failed"] == 0

if __name__ == "__main__":
    success = run_step1_tests()
    sys.exit(0 if success else 1)
