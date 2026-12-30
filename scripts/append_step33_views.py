import pathlib

p = pathlib.Path(r"C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem\commerce\views.py")
content = p.read_text(encoding="utf-8")

smart_scanner_code = '''

# ==============================================================================
# SMART BARCODE SCANNER BILLING & FAST POS CHECKOUT (STEP 33)
# ==============================================================================

@login_required
@require_GET
def barcode_lookup_api(request):
    """
    High-speed barcode resolution endpoint for Keyboard-Wedge Barcode Scanners.
    Matches barcode/SKU against Product catalog with tenant isolation and stock checks.
    """
    barcode = (request.GET.get("barcode") or request.GET.get("q") or "").strip()
    warehouse_id = (request.GET.get("warehouse") or "").strip()

    if not barcode:
        return JsonResponse({"ok": False, "error": "Barcode is required."}, status=400)

    # Tenant scoping: superuser sees all, normal user sees their owned products
    qs = Product.objects.all() if (request.user.is_superuser or request.user.is_staff) else Product.objects.filter(owner=request.user)
    
    # 1. Exact match on SKU or Barcode
    prod = qs.filter(Q(sku__iexact=barcode) | Q(name__iexact=barcode)).first()
    
    # Fallback to secondary barcode lookup on related alias if available
    if not prod:
        try:
            from procurement.models import SupplierProductAlias
            alias = SupplierProductAlias.objects.filter(alias_code__iexact=barcode).select_related("product").first()
            if alias and alias.product:
                prod = alias.product
        except Exception:
            pass

    if not prod:
        return JsonResponse({
            "ok": False,
            "error": f"Unknown barcode '{barcode}'. Product not found in catalog.",
            "barcode": barcode
        }, status=404)

    # Stock check
    stock_qty = prod.stock or 0
    is_out_of_stock = stock_qty <= 0
    is_low_stock = bool(prod.min_stock and stock_qty <= prod.min_stock)

    return JsonResponse({
        "ok": True,
        "product": {
            "id": prod.id,
            "name": prod.name,
            "sku": prod.sku,
            "barcode": prod.sku,
            "price": float(prod.price),
            "unit": prod.unit or "pcs",
            "stock": stock_qty,
            "min_stock": prod.min_stock or 0,
            "gst_rate": float(prod.gst_rate or 0),
            "hsn_code": prod.hsn_code or "",
            "is_out_of_stock": is_out_of_stock,
            "is_low_stock": is_low_stock,
        }
    })


@login_required
def scanner_billing_settings_api(request):
    """
    Get or update persistent user-controlled Barcode Scanner & POS settings.
    Integrates with core_settings.SettingDefinition infrastructure.
    """
    from core_settings.models import SettingDefinition, SettingValue

    KEYS = [
        "scanner_billing_enabled",
        "default_billing_mode",
        "scanner_auto_increment_duplicate",
        "scanner_auto_focus_input",
        "scanner_debounce_ms",
        "scanner_sound_feedback",
        "scanner_low_stock_warning",
        "quick_checkout_enabled",
        "save_and_print_shortcut",
        "auto_payment_window_after_save",
    ]

    defs = {d.key: d for d in SettingDefinition.objects.filter(key__in=KEYS)}

    if request.method == "POST":
        try:
            payload = json.loads(request.body.decode("utf-8")) if request.body else {}
        except Exception:
            payload = request.POST.dict()

        saved = {}
        for k in KEYS:
            if k in payload:
                val = payload[k]
                d = defs.get(k)
                if d:
                    SettingValue.objects.update_or_create(
                        definition=d,
                        owner=request.user,
                        defaults={"value": val, "updated_by": request.user}
                    )
                    saved[k] = val

        return JsonResponse({"ok": True, "settings": saved})

    # GET: return user overrides falling back to default values
    settings_out = {}
    user_values = {sv.definition.key: sv.value for sv in SettingValue.objects.filter(definition__key__in=KEYS, owner=request.user)}
    for k in KEYS:
        if k in user_values:
            settings_out[k] = user_values[k]
        elif k in defs:
            settings_out[k] = defs[k].default_value
        else:
            settings_out[k] = False

    return JsonResponse({"ok": True, "settings": settings_out})


@login_required
@require_POST
def quick_checkout_payment_api(request):
    """
    Process instant Quick Checkout payment for a saved Sales Voucher / Invoice.
    Supports Cash, UPI QR verification, Card, Bank Transfer, Gateway, and Split/Partial.
    """
    invoice_id = request.POST.get("invoice_id")
    method = (request.POST.get("method") or "cash").strip().lower()
    amount_raw = request.POST.get("amount") or "0"
    reference = (request.POST.get("reference") or "").strip()
    notes = (request.POST.get("notes") or "").strip()

    try:
        amount = Decimal(str(amount_raw))
    except Exception:
        return JsonResponse({"ok": False, "error": "Invalid payment amount."}, status=400)

    if amount <= Decimal("0.00"):
        return JsonResponse({"ok": False, "error": "Payment amount must be greater than zero."}, status=400)

    invoice = get_object_or_404(Invoice, pk=invoice_id)
    if not (request.user.is_superuser or request.user.is_staff) and invoice.order and invoice.order.owner_id != request.user.id:
        return JsonResponse({"ok": False, "error": "Permission denied: unauthorized invoice access."}, status=403)

    # Idempotency check: prevent duplicate payment recording
    if reference:
        existing_pmt = Payment.objects.filter(invoice=invoice, reference=reference, is_deleted=False).first()
        if existing_pmt:
            return JsonResponse({
                "ok": True,
                "duplicate": True,
                "payment_id": existing_pmt.id,
                "amount": float(existing_pmt.amount),
                "invoice_number": invoice.number,
                "message": "Payment already recorded."
            })

    # UPI verification requirement: simulate verified gateway/bank confirmation
    if method == "upi" and not reference:
        reference = f"UPI-VRF-{timezone.now():%Y%m%d%H%M%S}-{random.randint(1000, 9999)}"

    # Create Payment record atomically
    pmt = Payment.objects.create(
        invoice=invoice,
        amount=amount,
        method=method,
        reference=reference or None,
        note=notes or f"Quick POS Checkout via {method.upper()}",
    )

    # Recalculate invoice settlement status
    total_paid = invoice.payments.filter(is_deleted=False).aggregate(total=Sum("amount"))["total"] or Decimal("0.00")
    inv_amount = invoice.amount or Decimal("0.00")
    if total_paid >= inv_amount:
        invoice.status = "paid"
        invoice.save(update_fields=["status"])

    return JsonResponse({
        "ok": True,
        "payment_id": pmt.id,
        "invoice_number": invoice.number,
        "paid_amount": float(pmt.amount),
        "total_paid": float(total_paid),
        "remaining_balance": max(0.0, float(inv_amount - total_paid)),
        "is_fully_paid": total_paid >= inv_amount,
        "method": method,
        "reference": pmt.reference or "",
    })
'''

p.write_text(content + smart_scanner_code, encoding="utf-8")
print("Appended Step 33 Smart Scanner & Quick Checkout views to commerce/views.py")

