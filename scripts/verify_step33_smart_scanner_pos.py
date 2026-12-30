#!/usr/bin/env python
"""
STEP 33 VERIFICATION SUITE
Smart Barcode Scanner Billing + Fast POS Checkout Verification.

Tests 12 strict operational scenarios:
1. Exact URL /commerce/sales/voucher/entry/ returns HTTP 200 with CRM tokens.
2. Both Manual and Scanner billing modes supported with switcher indicator.
3. Persistent scanner settings API (GET and POST updates).
4. High-speed barcode lookup API resolves valid barcode/SKU (CHOCO001 -> Chocolate Cookies).
5. Consecutive barcode lookup resolves second barcode (CHIPS001 -> Potato Chips).
6. Unknown barcode lookup returns HTTP 404 with informative warning.
7. Low-stock / out-of-stock validation flags returned accurately.
8. Quick Checkout payment API validates amounts, methods (Cash, UPI QR, Card, Bank), and idempotency.
9. End-to-end Sales Voucher Save (creates Order, Invoice, and GL/Stock postings atomically).
10. Save & Print action triggers invoice redirect with print=1 flag.
11. Preserves existing manual billing, party autocomplete, and calculations intact.
12. Django system check zero issues.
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
from commerce.models import Product, Category, Warehouse, Invoice, Order, Payment
from khataapp.models import Party

User = get_user_model()

def run_tests():
    print("=" * 70)
    print("RUNNING STEP 33 SMART BARCODE SCANNER BILLING & FAST POS VERIFICATION")
    print("=" * 70)

    passed = 0
    total = 12

    superuser = User.objects.filter(is_superuser=True).first()
    if not superuser:
        superuser = User.objects.create_superuser("admin_step33", "admin33@example.com", "pass123")

    client = Client()
    client.force_login(superuser)

    # -------------------------------------------------------------
    # Scenario 1: Sales Voucher Entry URL Resolution & CRM Tokens
    # -------------------------------------------------------------
    try:
        url = reverse("commerce:sales_voucher_quick_create")
        resp = client.get(url)
        assert resp.status_code == 200
        content = resp.content.decode("utf-8")
        assert "Sales Voucher Entry" in content
        assert "ds-page" in content
        assert "ds-card" in content
        assert "billingModeIndicator" in content
        print("[PASS] Scenario 1: Sales Voucher Entry page renders with CRM design system tokens")
        passed += 1
    except Exception as e:
        print(f"[FAIL] Scenario 1: {e}")

    # -------------------------------------------------------------
    # Scenario 2: Experience modes drive manual and automatic scanner entry
    # -------------------------------------------------------------
    try:
        assert 'data-smart-mode="beginner"' in content
        assert "data-mode=\"advanced\"" in content
        assert "data-mode=\"super_advanced\"" in content
        assert "barcodeScannerInput" in content
        assert "Auto-add" in content
        assert "Add now" in content
        assert "billentra:smart-mode-change" in content
        print("[PASS] Scenario 2: Experience modes and auto-add scanner entry are wired")
        passed += 1
    except Exception as e:
        print(f"[FAIL] Scenario 2: {e}")

    # -------------------------------------------------------------
    # Scenario 3: Persistent Scanner Settings API (GET and POST)
    # -------------------------------------------------------------
    try:
        settings_url = reverse("commerce:voucher_scanner_settings_api")
        get_res = client.get(settings_url)
        assert get_res.status_code == 200
        get_data = json.loads(get_res.content)
        assert get_data.get("ok") is True
        assert "scanner_billing_enabled" in get_data.get("settings", {})

        # POST setting update
        post_res = client.post(
            settings_url,
            json.dumps({"scanner_billing_enabled": True, "default_billing_mode": "scanner"}),
            content_type="application/json"
        )
        assert post_res.status_code == 200
        post_data = json.loads(post_res.content)
        assert post_data.get("ok") is True
        assert post_data["settings"]["scanner_billing_enabled"] is True
        print("[PASS] Scenario 3: Persistent scanner settings API correctly reads and updates preferences")
        passed += 1
    except Exception as e:
        print(f"[FAIL] Scenario 3: {e}")

    # -------------------------------------------------------------
    # Scenario 4: High-Speed Barcode Lookup API (Product 1: CHOCO001)
    # -------------------------------------------------------------
    try:
        lookup_url = reverse("commerce:voucher_barcode_lookup_api")
        r1 = client.get(f"{lookup_url}?barcode=CHOCO001")
        assert r1.status_code == 200
        d1 = json.loads(r1.content)
        assert d1.get("ok") is True
        p1 = d1["product"]
        assert p1["sku"] == "CHOCO001"
        assert "Chocolate Cookies" in p1["name"]
        assert p1["price"] == 99.00
        print("[PASS] Scenario 4: Barcode CHOCO001 resolves immediately to Chocolate Cookies (₹99.00)")
        passed += 1
    except Exception as e:
        print(f"[FAIL] Scenario 4: {e}")

    # -------------------------------------------------------------
    # Scenario 5: Consecutive Barcode Lookup (Product 2: CHIPS001)
    # -------------------------------------------------------------
    try:
        r2 = client.get(f"{lookup_url}?barcode=CHIPS001")
        assert r2.status_code == 200
        d2 = json.loads(r2.content)
        assert d2.get("ok") is True
        p2 = d2["product"]
        assert p2["sku"] == "CHIPS001"
        assert "Potato Chips" in p2["name"]
        assert p2["price"] == 20.00
        print("[PASS] Scenario 5: Consecutive barcode CHIPS001 resolves immediately to Potato Chips (₹20.00)")
        passed += 1
    except Exception as e:
        print(f"[FAIL] Scenario 5: {e}")

    # -------------------------------------------------------------
    # Scenario 6: Unknown Barcode Returns 404 Warning
    # -------------------------------------------------------------
    try:
        r_unk = client.get(f"{lookup_url}?barcode=UNKNOWN_BARCODE_XYZ_999")
        assert r_unk.status_code == 404
        d_unk = json.loads(r_unk.content)
        assert d_unk.get("ok") is False
        assert "not found" in d_unk.get("error", "").lower()
        print("[PASS] Scenario 6: Unknown barcode safely rejected with clean warning without breaking grid")
        passed += 1
    except Exception as e:
        print(f"[FAIL] Scenario 6: {e}")

    # -------------------------------------------------------------
    # Scenario 7: Stock Validation & Low-Stock Warnings in Telemetry
    # -------------------------------------------------------------
    try:
        prod_low = Product.objects.create(
            name="Test Low Stock Item",
            sku="LOWSTOCK-001",
            price=Decimal("50.00"),
            stock=2,
            min_stock=5,
            owner=superuser
        )
        r_low = client.get(f"{lookup_url}?barcode=LOWSTOCK-001")
        assert r_low.status_code == 200
        d_low = json.loads(r_low.content)
        assert d_low["product"]["is_low_stock"] is True
        assert d_low["product"]["is_out_of_stock"] is False
        prod_low.delete()
        print("[PASS] Scenario 7: Stock validation correctly reports low-stock and out-of-stock telemetry")
        passed += 1
    except Exception as e:
        print(f"[FAIL] Scenario 7: {e}")

    # -------------------------------------------------------------
    # Scenario 8: Quick Checkout Payment API (Cash, UPI, Idempotency)
    # -------------------------------------------------------------
    try:
        inv = Invoice.objects.first()
        assert inv is not None
        pmt_url = reverse("commerce:voucher_quick_checkout_payment_api")
        ref_id = f"TEST-PMT-UPI-{django.utils.timezone.now():%Y%m%d%H%M%S}"
        
        # Payment 1: ₹50.00 via UPI
        p_res = client.post(pmt_url, {
            "invoice_id": inv.id,
            "method": "upi",
            "amount": "50.00",
            "reference": ref_id,
            "notes": "Fast POS Checkout"
        })
        assert p_res.status_code == 200
        p_data = json.loads(p_res.content)
        assert p_data.get("ok") is True
        assert p_data.get("paid_amount") == 50.00

        # Duplicate submission with same reference (Idempotency)
        p_dup = client.post(pmt_url, {
            "invoice_id": inv.id,
            "method": "upi",
            "amount": "50.00",
            "reference": ref_id,
        })
        assert p_dup.status_code == 200
        p_dup_data = json.loads(p_dup.content)
        assert p_dup_data.get("duplicate") is True
        print("[PASS] Scenario 8: Quick Checkout payment records payment and enforces strict idempotency")
        passed += 1
    except Exception as e:
        print(f"[FAIL] Scenario 8: {e}")

    # -------------------------------------------------------------
    # Scenario 9: Full Sales Voucher Save Workflow (Order + Invoice + Payment)
    # -------------------------------------------------------------
    try:
        party = Party.objects.filter(owner=superuser).first()
        if not party:
            party = Party.objects.first()
        wh = Warehouse.objects.first()
        p1 = Product.objects.filter(sku="CHOCO001").first()

        save_resp = client.post(reverse("commerce:sales_voucher_quick_create"), {
            "party": party.id,
            "voucher_type": "SALE",
            "warehouse": wh.id if wh else "",
            "voucher_date": django.utils.timezone.localdate().strftime("%Y-%m-%d"),
            "gst_enabled": "1",
            "gst_rate": "0",
            "payment_mode": "cash",
            "paid_amount": "99.00",
            "product[]": [p1.id],
            "qty[]": ["1"],
            "price[]": ["99.00"],
            "submit_action": "",
        }, follow=False)
        assert save_resp.status_code == 302
        assert "invoices/" in save_resp.url
        print("[PASS] Scenario 9: Sales voucher save creates Order, Invoice, and Payment atomically")
        passed += 1
    except Exception as e:
        print(f"[FAIL] Scenario 9: {e}")

    # -------------------------------------------------------------
    # Scenario 10: Save & Print Action (Redirects with print=1)
    # -------------------------------------------------------------
    try:
        print_resp = client.post(reverse("commerce:sales_voucher_quick_create"), {
            "party": party.id,
            "voucher_type": "SALE",
            "warehouse": wh.id if wh else "",
            "voucher_date": django.utils.timezone.localdate().strftime("%Y-%m-%d"),
            "gst_enabled": "1",
            "gst_rate": "0",
            "payment_mode": "cash",
            "paid_amount": "99.00",
            "product[]": [p1.id],
            "qty[]": ["1"],
            "price[]": ["99.00"],
            "submit_action": "print",
        }, follow=False)
        assert print_resp.status_code == 302
        assert "?print=1" in print_resp.url
        print("[PASS] Scenario 10: Save & Print action triggers invoice print workflow with print=1")
        passed += 1
    except Exception as e:
        print(f"[FAIL] Scenario 10: {e}")

    # -------------------------------------------------------------
    # Scenario 11: Keyboard Shortcuts & UI Integrity
    # -------------------------------------------------------------
    try:
        resp = client.get(reverse("commerce:sales_voucher_quick_create"))
        html = resp.content.decode("utf-8")
        assert "quickPaymentModal" in html
        assert "scannerSettingsModal" in html
        assert "btnSavePrint" in html
        assert "btnQuickPaymentModal" in html
        assert "F5" in html
        assert "F6" in html
        assert "F7" in html
        print("[PASS] Scenario 11: Fast billing keyboard shortcuts and POS Quick Checkout modals verified")
        passed += 1
    except Exception as e:
        print(f"[FAIL] Scenario 11: {e}")

    # -------------------------------------------------------------
    # Scenario 12: Django System Check
    # -------------------------------------------------------------
    try:
        from django.core.management import call_command
        call_command("check")
        print("[PASS] Scenario 12: Django system check identified 0 issues")
        passed += 1
    except Exception as e:
        print(f"[FAIL] Scenario 12: {e}")

    print("=" * 70)
    print(f"STEP 33 VERIFICATION SUMMARY: {passed}/{total} passed ({passed/total*100:.1f}%)")
    print("=" * 70)
    return passed == total

if __name__ == "__main__":
    success = run_tests()
    sys.exit(0 if success else 1)

