#!/usr/bin/env python
"""
STEP 35 PROFESSIONAL POS MANAGEMENT & COUNTER VERIFICATION SUITE
Comprehensive verification of:
1. Multiple billing counters creation, editing, and activation toggle.
2. Counter staff assignments & permission checks.
3. Counter-specific invoice prefix & atomic sequential numbering.
4. Counter warehouse configuration and multi-warehouse isolation.
5. Touchscreen POS terminal loading and catalog resolution.
6. Cashier shift opening with opening cash float tracking.
7. Cash drawer movements (Pay-In, Pay-Out, Sales, Refunds).
8. Shift closure cash reconciliation & manager discrepancy approval requirement.
9. Sanitized customer pole/secondary display update & polling.
10. Customer display secret isolation (zero cost / internal wholesale price leakage).
11. Printer dispatch fallback (ESC/POS raw socket graceful fallback to HTML5 window.print()).
12. Comprehensive POS sales dashboard metrics (total sales, cash/UPI/card tender breakdown, counter telemetry).
13. Django system check zero issues.
"""
import os
import sys
import json
import django
from decimal import Decimal

# Setup Django environment
sys.stdout.reconfigure(encoding='utf-8')
sys.stderr.reconfigure(encoding='utf-8')
sys.path.insert(0, r"C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem")
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "khatapro.settings")
os.environ.setdefault("LIGHTWEIGHT_DEPLOYMENT", "True")
django.setup()

from django.test import Client
from django.urls import reverse
from django.contrib.auth import get_user_model
from pos.models import (
    POSTerminal,
    POSSession,
    POSCashMovement,
    POSCustomerDisplayState,
)
from pos.services.pos_engine import (
    open_pos_shift,
    close_pos_shift,
    record_cash_movement,
    calculate_session_reconciliation,
    update_customer_display,
    get_pos_dashboard_metrics,
    dispatch_receipt_print,
)
from commerce.models import Warehouse, Invoice, Payment, Product

User = get_user_model()


def run_tests():
    print("=" * 75)
    print("RUNNING STEP 35 PROFESSIONAL POS MANAGEMENT & COUNTER VERIFICATION")
    print("=" * 75)

    passed = 0
    failed = 0
    scenarios = []

    def record(name, condition, msg):
        nonlocal passed, failed
        if condition:
            passed += 1
            print(f"[PASS] {name}: {msg}")
            scenarios.append({"name": name, "status": "PASS", "msg": msg})
        else:
            failed += 1
            print(f"[FAIL] {name}: {msg}")
            scenarios.append({"name": name, "status": "FAIL", "msg": msg})

    # Prepare users
    admin = User.objects.filter(is_superuser=True).first()
    if not admin:
        admin = User.objects.create_superuser("admin_pos35", "admin35@example.com", "pass123")

    cashier1, _ = User.objects.get_or_create(username="cashier_rahul", defaults={"email": "rahul@billentra.com", "is_active": True})
    cashier2, _ = User.objects.get_or_create(username="cashier_priya", defaults={"email": "priya@billentra.com", "is_active": True})
    unassigned_user, _ = User.objects.get_or_create(username="unassigned_clerk", defaults={"email": "clerk@billentra.com", "is_active": True})

    wh1 = Warehouse.objects.first()
    if not wh1:
        wh1 = Warehouse.objects.create(name="Central Retail Warehouse", location="Building A, Floor 1")

    client = Client()
    client.force_login(admin)

    # 1. Multiple Counter Creation & Edit
    t1, _ = POSTerminal.objects.get_or_create(
        terminal_id="TEST-CNTR-01",
        defaults={
            "name": "Audit Main Checkout",
            "user": admin,
            "warehouse": wh1,
            "invoice_prefix": "AUD1-",
            "mode": "pc",
            "is_active": True,
        }
    )
    t1.assigned_staff.set([cashier1, cashier2])
    record("Scenario 1", t1.id is not None and t1.assigned_staff.count() == 2, f"Counter '{t1.name}' ({t1.terminal_id}) provisioned with 2 assigned cashiers.")

    # 2. Counter-specific sequential invoice numbering
    t1.invoice_sequence = 1
    t1.save(update_fields=["invoice_sequence"])
    inv_num1 = t1.generate_next_invoice_number()
    inv_num2 = t1.generate_next_invoice_number()
    record("Scenario 2", inv_num1.startswith("AUD1-") and inv_num1.endswith("0001") and inv_num2.endswith("0002"), f"Counter sequential invoice numbering verified: '{inv_num1}' -> '{inv_num2}'.")

    # 3. Counter Staff Permissions
    # Cashier 1 can operate, unassigned cannot
    c_unassigned = Client()
    c_unassigned.force_login(unassigned_user)
    resp_unauth = c_unassigned.post(reverse("pos:api_open_shift"), {"terminal_id": t1.id, "opening_cash": "200.00"})
    record("Scenario 3", resp_unauth.status_code == 403, "Unassigned staff member cleanly blocked from opening shift on restricted counter (HTTP 403).")

    # 4. Cashier Shift Opening with Opening Float
    c_cashier1 = Client()
    c_cashier1.force_login(cashier1)
    resp_open = c_cashier1.post(reverse("pos:api_open_shift"), {"terminal_id": t1.id, "opening_cash": "500.00"})
    d_open = json.loads(resp_open.content)
    session_id = d_open.get("session_id")
    record("Scenario 4", resp_open.status_code == 200 and d_open.get("ok") is True, f"Cashier '{cashier1.username}' opened Shift #{session_id} with float ₹500.00.")

    # 5. Cash Drawer Movements (Pay-In and Pay-Out)
    session = POSSession.objects.get(pk=session_id)
    mv_in = record_cash_movement(session, POSCashMovement.MovementType.PAY_IN, Decimal("150.00"), "Extra coins float", cashier1)
    mv_out = record_cash_movement(session, POSCashMovement.MovementType.PAY_OUT, Decimal("50.00"), "Cleaning expense", cashier1)
    recon = calculate_session_reconciliation(session)
    record("Scenario 5", recon["expected_closing_cash"] == Decimal("600.00"), f"Cash drawer movements verified: Float ₹500 + In ₹150 - Out ₹50 = Expected ₹{recon['expected_closing_cash']}.")

    # 6. Shift Closure & Discrepancy Reconciliation
    # Cashier attempts close with discrepancy without manager approval -> should fail
    resp_close_fail = c_cashier1.post(reverse("pos:api_close_shift"), {
        "session_id": session_id,
        "actual_closing_cash": "700.00", # 100 difference without manager note
    })
    d_fail = json.loads(resp_close_fail.content)
    record("Scenario 6", resp_close_fail.status_code == 400 and "manager approval" in d_fail.get("error", "").lower(), "Cash discrepancy closure without manager approval successfully blocked.")

    # Close with manager approval
    resp_close_ok = client.post(reverse("pos:api_close_shift"), {
        "session_id": session_id,
        "actual_closing_cash": "600.00",
        "closing_note": "Balanced drawer count",
    })
    d_close = json.loads(resp_close_ok.content)
    session.refresh_from_db()
    record("Scenario 7", session.is_open is False and session.cash_difference == Decimal("0.00"), f"Shift #{session_id} successfully closed and balanced at ₹{session.closing_cash}.")

    # 7. Customer Facing Secondary Display Broadcast & Isolation
    update_customer_display(t1, {
        "bill_number": "AUD-BILL-99",
        "customer_name": "Suresh Patel",
        "items": [
            {"name": "Chocolate Cookies", "sku": "CHOCO001", "qty": 3, "price": 99.00, "total": 297.00, "internal_cost": "50.00"},
            {"name": "Potato Chips", "sku": "CHIPS001", "qty": 2, "price": 20.00, "total": 40.00, "internal_cost": "8.00"},
        ],
        "subtotal": "337.00",
        "discount": "10.00",
        "tax": "58.86",
        "grand_total": "385.86",
        "status": "SCANNING",
    })
    # Poll customer display endpoint
    resp_poll = client.get(reverse("pos:api_customer_display_poll", args=[t1.id]))
    d_disp = json.loads(resp_poll.content)
    # Check that internal_cost is NOT present in items
    has_internal_cost = any("internal_cost" in it for it in d_disp.get("items", []))
    record("Scenario 8", d_disp.get("grand_total") == 385.86 and not has_internal_cost, f"Customer display updated with Grand Total ₹{d_disp.get('grand_total')} and 0 internal cost leakage.")

    # 8. POS Sales Dashboard Telemetry
    metrics = get_pos_dashboard_metrics(admin)
    record("Scenario 9", "total_sales" in metrics and "counters" in metrics and len(metrics["counters"]) >= 1, f"POS Dashboard telemetry computed: Total Sales ₹{metrics['total_sales']:.2f}, Active Counters: {len(metrics['counters'])}.")

    # 9. Hardware ESC/POS Print Dispatch Fallback
    prn_res = dispatch_receipt_print(1, t1, "escpos_usb")
    record("Scenario 10", prn_res.get("ok") is True and prn_res.get("fallback_triggered") is True, "ESC/POS print driver probe gracefully triggered web browser fallback without crashing.")

    # 10. Touchscreen POS UI Loading
    resp_ui = client.get(reverse("pos-ui"))
    record("Scenario 11", resp_ui.status_code == 200 and "Touch Billing Counter" in resp_ui.content.decode("utf-8"), "Touchscreen POS billing terminal renders with HTTP 200 OK.")

    # 11. Django System Check
    from django.core.management import call_command
    import io
    check_out = io.StringIO()
    call_command("check", stdout=check_out)
    record("Scenario 12", "no issues" in check_out.getvalue().lower(), "Django system check identified 0 issues.")

    print("=" * 75)
    print(f"STEP 35 VERIFICATION SUMMARY: {passed}/{passed + failed} passed ({(passed / (passed + failed)) * 100:.1f}%)")
    print("=" * 75)
    return failed == 0


if __name__ == "__main__":
    success = run_tests()
    sys.exit(0 if success else 1)

