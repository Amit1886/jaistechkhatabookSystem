from decimal import Decimal
from difflib import SequenceMatcher
from uuid import uuid4

from django.db import transaction
from django.db.models import Q, Sum
from django.utils import timezone
from django.views.generic import TemplateView
from rest_framework import decorators, permissions, response, status, viewsets
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated

from commerce.models import Category as CommerceCategory
from commerce.models import Invoice as CommerceInvoice
from commerce.models import Order as CommerceOrder
from commerce.models import OrderItem as CommerceOrderItem
from commerce.models import Payment as CommercePayment
from commerce.models import Product as CommerceProduct
from khataapp.models import Party
from orders.models import Order, POSBill
from orders.services.order_engine import place_order
from products.models import Category, Product, WarehouseInventory

from .models import POSHoldBill, POSReprintLog, POSSession, POSTerminal
from .serializers import POSHoldBillSerializer, POSReprintLogSerializer, POSSessionSerializer, POSTerminalSerializer
from .services.pos_engine import hold_bill, retrieve_hold_bill


class POSView(TemplateView):
    template_name = "pos/terminal.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        user = self.request.user
        gateway_configured = False
        gateway_name = None
        if user and user.is_authenticated:
            from payments.services.settlement import gateway_for_owner
            gw = gateway_for_owner(user, "pos")
            if gw:
                gateway_configured = True
                gateway_name = getattr(gw, "provider", "razorpay").capitalize()
        ctx["gateway_configured"] = gateway_configured
        ctx["gateway_name"] = gateway_name
        from content_studio.channel_runtime import resolve_channel_screen_design
        ctx["channel_screen_design"] = resolve_channel_screen_design("pos", user=user)
        terminal = None
        if user and user.is_authenticated:
            terminal = POSTerminal.objects.filter(user=user, is_active=True).first()
            if not terminal and (user.is_superuser or user.is_staff):
                terminal = POSTerminal.objects.filter(is_active=True).first()
        ctx["terminal"] = terminal
        ctx["terminal_id"] = terminal.id if terminal else None
        return ctx


class POSTerminalViewSet(viewsets.ModelViewSet):
    queryset = POSTerminal.objects.select_related("user").all()
    serializer_class = POSTerminalSerializer
    permission_classes = [permissions.IsAuthenticated]


class POSSessionViewSet(viewsets.ModelViewSet):
    queryset = POSSession.objects.select_related("terminal", "cashier").all()
    serializer_class = POSSessionSerializer
    permission_classes = [permissions.IsAuthenticated]


class POSHoldBillViewSet(viewsets.ModelViewSet):
    queryset = POSHoldBill.objects.select_related("session").all()
    serializer_class = POSHoldBillSerializer
    permission_classes = [permissions.IsAuthenticated]

    @decorators.action(detail=False, methods=["post"])
    def hold(self, request):
        session_id = request.data.get("session_id")
        # If session_id not provided, try to find an open session for the current user
        if not session_id:
            open_session = POSSession.objects.filter(cashier=request.user, is_open=True).first()
            if open_session:
                session_id = open_session.id
        if not session_id:
            return response.Response({"detail": "session_id is required or an open session must exist for the user."}, status=400)

        bill = hold_bill(session_id, request.data.get("payload", {}))
        return response.Response(self.get_serializer(bill).data)

    @decorators.action(detail=False, methods=["get"], url_path="retrieve-hold")
    def retrieve_hold(self, request):
        code = request.query_params.get("hold_code", "")
        bill = retrieve_hold_bill(code)
        return response.Response(self.get_serializer(bill).data if bill else {})


class POSReprintLogViewSet(viewsets.ModelViewSet):
    queryset = POSReprintLog.objects.select_related("order", "cashier").all()
    serializer_class = POSReprintLogSerializer
    permission_classes = [permissions.IsAuthenticated]


def _money(value):
    return Decimal(str(value or "0")).quantize(Decimal("0.01"))


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def gateway_intent(request):
    # An intent must be bound to a server-created invoice.  The old endpoint
    # accepted a client amount before that binding existed, so it is retired.
    return response.Response({"detail": "Create the POS checkout first to obtain a payment intent."}, status=409)


def _product_payload(product):
    stock = (
        WarehouseInventory.objects.filter(product=product)
        .aggregate(total=Sum("available_qty"))["total"]
        or 0
    )
    if not stock:
        # Check authoritative commerce.Product master stock
        try:
            from commerce.models import Product as CommerceProduct
            cp = CommerceProduct.objects.filter(sku=product.sku).first()
            if cp:
                stock = int(getattr(cp, "stock", 0) or 0)
        except Exception:
            pass
    return {
        "id": product.id,
        "name": product.name,
        "sku": product.sku,
        "barcode": product.barcode,
        "category": product.category.name if product.category else "General",
        "mrp": str(product.mrp),
        "b2c_price": str(product.b2c_price),
        "b2b_price": str(product.b2b_price),
        "wholesale_price": str(product.wholesale_price),
        "gst_percent": str(product.gst_percent),
        "stock": stock,
        "image": product.primary_image_url,
        "allow_oos": product.allow_oos,
    }


def _catalog_match_score(product, query):
    query = (query or "").strip().lower()
    if not query:
        return 0
    name = (getattr(product, "name", "") or "").lower()
    sku = (getattr(product, "sku", "") or "").lower()
    barcode = (getattr(product, "barcode", "") or "").lower()
    haystack = " ".join([name, sku, barcode]).strip()
    if not haystack:
        return 0
    if query in {sku, barcode, str(getattr(product, "id", ""))}:
        return 100
    if name.startswith(query) or sku.startswith(query) or barcode.startswith(query):
        return 92
    if query in haystack:
        return 82
    best_word = max((SequenceMatcher(None, query, word).ratio() for word in haystack.split()), default=0)
    full_score = SequenceMatcher(None, query, haystack[: max(len(query) + 8, 12)]).ratio()
    return int(max(best_word, full_score) * 70)


def _txn_mode(mode):
    mode = (mode or "cash").lower()
    if mode in {"cash", "upi", "bank", "cheque", "online"}:
        return mode
    return "online"


def _commerce_product_for(platform_product, owner):
    product = CommerceProduct.objects.filter(sku=platform_product.sku).first()
    if product:
        return product
    category = None
    if platform_product.category:
        category = CommerceCategory.objects.filter(owner=owner, name=platform_product.category.name).first()
        if not category:
            category = CommerceCategory.objects.create(
                owner=owner,
                name=platform_product.category.name,
                description="Synced from POS catalog",
            )
    return CommerceProduct.objects.create(
        owner=owner,
        name=platform_product.name,
        category=category,
        price=platform_product.b2c_price,
        stock=0,
        min_stock=0,
        sku=platform_product.sku,
        description=platform_product.description,
        unit="pcs",
        hsn_code=platform_product.hs_code or "",
        gst_rate=platform_product.gst_percent,
    )


def _custom_commerce_product(*, owner, name, price, gst_percent):
    sku = f"POS-CUSTOM-{uuid4().hex[:10].upper()}"
    category = CommerceCategory.objects.filter(owner=owner, name="POS Custom").first()
    if not category:
        category = CommerceCategory.objects.create(owner=owner, name="POS Custom", description="Loose/custom POS items")
    return CommerceProduct.objects.create(
        owner=owner,
        name=name[:100] or "Custom Item",
        category=category,
        price=price,
        stock=0,
        min_stock=0,
        sku=sku,
        description="Created from POS custom item",
        unit="pcs",
        gst_rate=gst_percent,
    )


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def catalog(request):
    q = (request.GET.get("q") or "").strip()
    category = (request.GET.get("category") or "").strip()
    mode = (request.GET.get("mode") or "retail").strip().lower()

    products = Product.objects.select_related("category").filter(is_active=True).order_by("name")
    if category and category != "all":
        products = products.filter(category__name__iexact=category)
    if q:
        if len(q) >= 3:
            broad_qs = products.filter(Q(name__icontains=q) | Q(sku__icontains=q) | Q(barcode__icontains=q))[:350]
            broad_products = list(broad_qs)
            if len(broad_products) < 12:
                broad_products = list(products[:600])
            scored = [
                (score, product)
                for product in broad_products
                if (score := _catalog_match_score(product, q)) >= 30
            ]
            scored.sort(key=lambda row: (-row[0], row[1].name.lower(), row[1].id))
            products = [product for _, product in scored[:120]]
        else:
            products = products.filter(Q(name__icontains=q) | Q(sku__icontains=q) | Q(barcode__icontains=q))

    if not isinstance(products, list):
        products = list(products[:120])
    categories = list(
        Category.objects.filter(is_active=True, products__is_active=True)
        .distinct()
        .order_by("name")
        .values_list("name", flat=True)
    )
    payload = [_product_payload(product) for product in products]
    return response.Response(
        {
            "mode": mode,
            "categories": categories,
            "products": payload,
            "terminal": {
                "currency": "INR",
                "payment_modes": ["cash", "upi", "razorpay", "card", "wallet", "split"],
                "gateway_configured": bool(__import__("payments.services.settlement", fromlist=["gateway_for_owner"]).gateway_for_owner(request.user, "pos")),
                "gateway_provider": "razorpay" if bool(__import__("payments.services.settlement", fromlist=["gateway_for_owner"]).gateway_for_owner(request.user, "pos")) else None,
                "price_modes": ["retail", "wholesale", "b2b"],
                "hardware": {
                    "barcode_keyboard": True,
                    "web_serial": True,
                    "thermal_print": True,
                    "offline_queue": True,
                    "touch": True,
                },
            },
        }
    )


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def customers(request):
    q = (request.GET.get("q") or "").strip()
    parties = Party.objects.filter(owner=request.user, party_type="customer", is_active=True).order_by("name")
    if q:
        parties = parties.filter(Q(name__icontains=q) | Q(mobile__icontains=q) | Q(email__icontains=q) | Q(gst__icontains=q))
    return response.Response(
        {
            "customers": [
                {
                    "id": party.id,
                    "name": party.name,
                    "mobile": party.mobile,
                    "email": party.email,
                    "gst": party.gst,
                    "address": party.address,
                    "balance": str(party.balance()),
                }
                for party in parties[:100]
            ]
        }
    )


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def checkout(request):
    items = request.data.get("items") or []
    if not items:
        return response.Response({"detail": "No items in cart."}, status=status.HTTP_400_BAD_REQUEST)
    client_ref = (request.data.get("client_ref") or "").strip()
    if client_ref:
        from payments.models import PaymentTransaction
        existing_txn = PaymentTransaction.objects.select_related("invoice").filter(user=request.user, idempotency_key=client_ref).first()
        if existing_txn:
            return response.Response({
                "ok": True, "duplicate": True,
                "transaction_id": existing_txn.id,
                "payment_pending": existing_txn.status in {PaymentTransaction.Status.INITIATED, PaymentTransaction.Status.PENDING},
                "receipt_printable": existing_txn.status == PaymentTransaction.Status.SUCCESS,
                "invoice_number": existing_txn.invoice.number if existing_txn.invoice else "",
                "total": str(existing_txn.amount),
            })
    if client_ref:
        existing_payment = (
            CommercePayment.objects.select_related("invoice", "invoice__order")
            .filter(invoice__order__owner=request.user, reference=client_ref, is_deleted=False)
            .order_by("-id")
            .first()
        )
        if existing_payment:
            invoice = existing_payment.invoice
            order = invoice.order
            return response.Response(
                {
                    "ok": True,
                    "duplicate": True,
                    "commerce_order_id": order.id,
                    "invoice_id": invoice.id,
                    "invoice_number": invoice.number,
                    "bill_number": client_ref,
                    "total": str(invoice.amount),
                    "paid": str(existing_payment.amount),
                    "change": "0.00",
                    "created_at": timezone.localtime(invoice.created_at).strftime("%d %b %Y %H:%M"),
                }
            )

    discount_total = _money(request.data.get("discount_total"))
    payments = request.data.get("payments") or []
    payment_mode = (request.data.get("payment_mode") or (payments[0].get("mode") if payments else "cash")).lower()
    tender_total = sum((_money(p.get("amount")) for p in payments), Decimal("0.00"))

    # Multi-Tenant Gateway Universal Orchestration
    try:
        from payments.models.gateway_config import TenantPaymentGatewayConfig
        online_providers = {c[0] for c in TenantPaymentGatewayConfig.Provider.choices}
    except (ImportError, ModuleNotFoundError):
        online_providers = set()
    gateway_payment = payment_mode in online_providers or payment_mode in ("gateway", "online")

    order_items = []
    subtotal = Decimal("0.00")
    for item in items:
        product_id = item.get("product_id") or item.get("id")
        qty = int(Decimal(str(item.get("qty") or "1")))
        if qty <= 0:
            continue
        if product_id:
            product = Product.objects.filter(id=product_id, is_active=True).first()
            if not product:
                return response.Response({"detail": f"Product not found: {product_id}"}, status=status.HTTP_400_BAD_REQUEST)
            if getattr(product, "track_inventory", False) and not getattr(product, "allow_oos", False):
                from django.db.models import Sum
                try:
                    from commerce.models import WarehouseStock
                    available = WarehouseStock.objects.filter(product=product).aggregate(total=Sum("qty"))["total"] or 0
                except (ImportError, Exception):
                    available = 0
                if available < qty:
                    return response.Response(
                        {"detail": f"Insufficient stock for {product.name}: available {available}, requested {qty}."},
                        status=status.HTTP_400_BAD_REQUEST,
                    )
            unit_price = _money(item.get("unit_price") or item.get("price") or product.b2c_price)
        else:
            unit_price = _money(item.get("unit_price") or item.get("price"))
            category, _ = Category.objects.get_or_create(slug="pos-custom", defaults={"name": "POS Custom"})
            sku = f"POS-CUSTOM-{uuid4().hex[:10].upper()}"
            product = Product.objects.create(
                name=(item.get("name") or "Custom Item")[:200],
                category=category,
                sku=sku,
                barcode=sku,
                gst_percent=_money(item.get("gst_percent")),
                mrp=unit_price,
                b2b_price=unit_price,
                b2c_price=unit_price,
                wholesale_price=unit_price,
                track_inventory=False,
                allow_oos=True,
                is_active=True,
            )
        line_discount = _money(item.get("discount"))
        subtotal += (unit_price * qty) - line_discount
        order_items.append(
            {
                "product_id": product.id,
                "qty": qty,
                "unit_price": str(unit_price),
                "discount": str(line_discount),
                "unit_cost": str(item.get("unit_cost") or "0.00"),
            }
        )

    total = subtotal - discount_total
    if total < 0:
        total = Decimal("0.00")
    if not gateway_payment and (tender_total <= 0 or tender_total < total):
        return response.Response({"detail": "Tender amount is less than payable total."}, status=status.HTTP_400_BAD_REQUEST)

    with transaction.atomic():
        price_mode = (request.data.get("price_mode") or "retail").strip().lower()
        channel = "b2c" if price_mode == "retail" else "b2b" if price_mode == "b2b" else "pos"
        platform_order = place_order(
            {
                "channel": channel,
                "order_type": Order.OrderType.POS,
                "items": order_items,
                "walk_in_customer_name": request.data.get("customer_name", "") or "Walk-in Customer",
                "notes": request.data.get("notes", ""),
            },
            actor=request.user,
        )
        if discount_total:
            platform_order.discount_amount = (platform_order.discount_amount or Decimal("0.00")) + discount_total
            platform_order.total_amount = max((platform_order.total_amount or Decimal("0.00")) - discount_total, Decimal("0.00"))
            platform_order.save(update_fields=["discount_amount", "total_amount", "updated_at"])

        bill = POSBill.objects.create(
            order=platform_order,
            bill_number=f"POS-{timezone.now():%y%m%d}-{uuid4().hex[:6].upper()}",
            cashier=request.user,
            terminal_id=request.data.get("terminal_id") or "WEB-POS",
            payment_mode="razorpay" if gateway_payment else payment_mode,
            printed_at=None,
        )

        party_id = request.data.get("party_id") or request.data.get("customer_id")
        customer_name = (request.data.get("customer_name") or "").strip()
        party = None
        if party_id:
            party = Party.objects.filter(id=party_id, owner=request.user, party_type="customer").first()
        if not party:
            party = Party.objects.filter(
                owner=request.user,
                party_type="customer",
                name=customer_name or "Walk-in Customer",
            ).first()
        if not party:
            party = Party.objects.create(
                owner=request.user,
                party_type="customer",
                name=customer_name or "Walk-in Customer",
                mobile=request.data.get("customer_mobile") or "",
            )

        commerce_order = CommerceOrder.objects.create(
            owner=request.user,
            party=party,
            placed_by="user",
            status="completed",
            order_type="SALE",
            order_source="POS",
            notes=f"POS Bill {bill.bill_number}; platform order {platform_order.order_number}",
            discount_type="flat" if discount_total else "none",
            discount_value=discount_total,
            discount_amount=discount_total,
        )

        commerce_tax_percent = Decimal("0.00")
        for item in items:
            product_id = item.get("product_id") or item.get("id")
            qty = int(Decimal(str(item.get("qty") or "1")))
            if qty <= 0:
                continue
            unit_price = _money(item.get("unit_price") or item.get("price"))
            line_gst = _money(item.get("gst_percent"))
            commerce_product = None
            if product_id:
                platform_product = Product.objects.filter(id=product_id).first()
                if platform_product:
                    commerce_product = _commerce_product_for(platform_product, request.user)
                    line_gst = platform_product.gst_percent or line_gst
                    if not unit_price:
                        unit_price = platform_product.b2c_price
            if not commerce_product:
                commerce_product = _custom_commerce_product(
                    owner=request.user,
                    name=item.get("name") or "Custom Item",
                    price=unit_price,
                    gst_percent=line_gst,
                )
            commerce_tax_percent = max(commerce_tax_percent, Decimal(str(line_gst or "0")))
            CommerceOrderItem.objects.create(
                order=commerce_order,
                product=commerce_product,
                qty=qty,
                price=unit_price,
                tax_percent=line_gst,
                raw_name=item.get("name") or "",
            )

        commerce_order.tax_percent = commerce_tax_percent
        commerce_order.save()
        commerce_invoice = CommerceInvoice.objects.create(
            order=commerce_order,
            gst_type="GST" if commerce_tax_percent > 0 else "NON_GST",
            amount=commerce_order.total_amount(),
            status="unpaid",
        )
        payment_reference = client_ref or bill.bill_number
        if gateway_payment:
            from payments.services.payment_orchestrator import UniversalPaymentOrchestrator
            try:
                target_provider = payment_mode if payment_mode in online_providers else None
                checkout_res = UniversalPaymentOrchestrator.initiate_checkout(
                    amount=commerce_invoice.amount,
                    invoice=commerce_invoice,
                    order=platform_order,
                    preferred_provider=target_provider,
                    user=request.user,
                    channel="pos",
                    idempotency_key=client_ref or f"POS-{bill.id}",
                )
                from payments.models import PaymentTransaction
                payment_txn = PaymentTransaction.objects.get(id=checkout_res["transaction_id"])
                intent = checkout_res.get("raw_response", {})
            except Exception as exc:
                transaction.set_rollback(True)
                return response.Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
            return response.Response({
                "ok": True, "payment_pending": True, "receipt_printable": False,
                "transaction_id": payment_txn.id, "invoice_id": commerce_invoice.id,
                "invoice_number": commerce_invoice.number, "bill_number": bill.bill_number,
                "total": str(commerce_invoice.amount), "gateway_intent": intent,
            }, status=status.HTTP_201_CREATED)

        CommercePayment.objects.create(
            invoice=commerce_invoice, amount=commerce_invoice.amount, method=payment_mode,
            reference=payment_reference, note="Cashier-confirmed POS payment",
        )
        commerce_invoice.status = "paid"
        commerce_invoice.save(update_fields=["status"])
        from payments.models import PaymentTransaction
        pay_mode = payment_mode if payment_mode in ("cash", "upi", "card") else "cash"
        PaymentTransaction.objects.create(
            order=platform_order, invoice=commerce_invoice, user=request.user,
            mode=pay_mode, status=PaymentTransaction.Status.SUCCESS, amount=commerce_invoice.amount,
            provider=pay_mode, currency="INR", external_ref=payment_reference,
            settled_at=timezone.now(), payload={"channel": "pos", "cashier_confirmed": True},
        )

    return response.Response(
        {
            "ok": True,
            "order_id": platform_order.id,
            "order_number": platform_order.order_number,
            "commerce_order_id": commerce_order.id,
            "invoice_id": commerce_invoice.id,
            "invoice_number": commerce_invoice.number,
            "bill_number": bill.bill_number,
            "subtotal": str(platform_order.subtotal),
            "discount": str(platform_order.discount_amount),
            "tax": str(platform_order.tax_amount),
            "total": str(commerce_invoice.amount),
            "paid": str(tender_total or commerce_invoice.amount),
            "change": str(max((tender_total or commerce_invoice.amount) - commerce_invoice.amount, Decimal("0.00"))),
            "receipt_printable": True,
            "created_at": timezone.localtime(platform_order.created_at).strftime("%d %b %Y %H:%M"),
        },
        status=status.HTTP_201_CREATED,
    )


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def gateway_callback(request):
    """Record a browser signature without treating it as settlement."""
    from payments.services.settlement import PaymentError, record_browser_signature
    try:
        txn = record_browser_signature(
            transaction_id=int(request.data.get("transaction_id")), owner=request.user,
            order_id=str(request.data.get("razorpay_order_id") or ""),
            payment_id=str(request.data.get("razorpay_payment_id") or ""),
            signature=str(request.data.get("razorpay_signature") or ""),
        )
    except (PaymentError, TypeError, ValueError):
        return response.Response({"detail": "Gateway callback could not be verified."}, status=400)
    return response.Response({"ok": True, "transaction_id": txn.id, "payment_pending": True, "receipt_printable": False})


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def payment_status(request, transaction_id: int):
    from payments.models import PaymentTransaction
    txn = PaymentTransaction.objects.select_related("invoice", "order").filter(id=transaction_id, user=request.user).first()
    if not txn:
        return response.Response({"detail": "Payment transaction not found."}, status=404)
    paid = txn.status == PaymentTransaction.Status.SUCCESS
    bill = POSBill.objects.filter(order=txn.order).first()
    return response.Response({
        "ok": True, "transaction_id": txn.id, "payment_status": txn.status,
        "receipt_printable": paid, "invoice_number": txn.invoice.number if txn.invoice else "",
        "bill_number": bill.bill_number if bill else "", "total": str(txn.amount),
        "commerce_order_id": txn.invoice.order_id if txn.invoice else None,
    })


# ==============================================================================
# STEP 35: PROFESSIONAL POS DASHBOARD, COUNTER, SHIFT & CUSTOMER DISPLAY VIEWS
# ==============================================================================
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import JsonResponse, HttpResponseForbidden
from django.views.decorators.http import require_GET, require_POST
from django.utils.dateparse import parse_date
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
    get_user_counter_limit,
    check_counter_entitlement,
)
from commerce.models import Warehouse, Product as CommerceProduct, Invoice


@login_required
def pos_dashboard_view(request):
    """
    Enterprise POS Sales Dashboard:
    Real-time KPI metrics, Payment breakdown, Counter and Staff Shift performance.
    """
    date_from_str = request.GET.get("from")
    date_to_str = request.GET.get("to")
    date_from = parse_date(date_from_str) if date_from_str else None
    date_to = parse_date(date_to_str) if date_to_str else None

    metrics = get_pos_dashboard_metrics(request.user, date_from=date_from, date_to=date_to)
    counters = POSTerminal.objects.all() if (request.user.is_superuser or request.user.is_staff) else POSTerminal.objects.filter(user=request.user)

    ctx = {
        "metrics": metrics,
        "counters": counters,
        "active_date_from": metrics["date_from"],
        "active_date_to": metrics["date_to"],
    }
    return render(request, "pos/dashboard.html", ctx)


@login_required
def pos_counters_list_view(request):
    """
    List, filter, and manage POS Counters / Terminals.
    """
    qs = POSTerminal.objects.select_related("user", "warehouse").prefetch_related("assigned_staff")
    if not (request.user.is_superuser or request.user.is_staff):
        qs = qs.filter(Q(user=request.user) | Q(assigned_staff=request.user)).distinct()

    warehouses = Warehouse.objects.all()
    from django.contrib.auth import get_user_model
    User = get_user_model()
    staff_members = User.objects.filter(is_active=True).order_by("username")

    max_counters = get_user_counter_limit(request.user)
    active_counters_count = qs.filter(is_active=True).count()
    ctx = {
        "counters": qs,
        "warehouses": warehouses,
        "staff_members": staff_members,
        "max_counters": max_counters,
        "active_counters_count": active_counters_count,
        "can_create_counter": active_counters_count < max_counters or request.user.is_superuser or request.user.is_staff,
    }
    return render(request, "pos/counters_list.html", ctx)


@login_required
def pos_counter_create_or_edit_view(request, pk=None):
    """
    Create or edit a billing counter / terminal.
    """
    counter = get_object_or_404(POSTerminal, pk=pk) if pk else None
    if counter and not (request.user.is_superuser or request.user.is_staff) and counter.user_id != request.user.id:
        messages.error(request, "Permission denied: unauthorized counter edit.")
        return redirect("pos:counter_list")

    if request.method == "POST":
        name = request.POST.get("name", "").strip()
        terminal_id = request.POST.get("terminal_id", "").strip()
        warehouse_id = request.POST.get("warehouse")
        invoice_prefix = request.POST.get("invoice_prefix", "POS-").strip()
        mode = request.POST.get("mode", "pc")
        company_name = request.POST.get("company_name", "").strip()
        branch_name = request.POST.get("branch_name", "").strip()
        is_active = bool(request.POST.get("is_active"))
        staff_ids = request.POST.getlist("assigned_staff")

        if not name or not terminal_id:
            messages.error(request, "Counter name and Counter ID are required.")
            return redirect("pos:counter_list")

        if not counter or (not counter.is_active and is_active):
            allowed, limit, active_c, err_msg = check_counter_entitlement(request.user, current_counter_id=counter.id if counter else None)
            if is_active and not allowed:
                messages.error(request, err_msg)
                return redirect("pos:counter_list")

        if counter:
            counter.name = name
            counter.terminal_id = terminal_id
            counter.warehouse_id = warehouse_id or None
            counter.invoice_prefix = invoice_prefix or "POS-"
            counter.mode = mode
            counter.company_name = company_name
            counter.branch_name = branch_name
            counter.is_active = is_active
            counter.save()
            counter.assigned_staff.set(staff_ids)
            messages.success(request, f'Counter "{counter.name}" updated successfully.')
        else:
            if POSTerminal.objects.filter(terminal_id=terminal_id).exists():
                messages.error(request, f'Counter with ID "{terminal_id}" already exists.')
                return redirect("pos:counter_list")
            new_counter = POSTerminal.objects.create(
                name=name,
                terminal_id=terminal_id,
                user=request.user,
                warehouse_id=warehouse_id or None,
                invoice_prefix=invoice_prefix or "POS-",
                mode=mode,
                company_name=company_name,
                branch_name=branch_name,
                is_active=is_active,
            )
            new_counter.assigned_staff.set(staff_ids)
            messages.success(request, f'Counter "{new_counter.name}" created successfully.')

        return redirect("pos:counter_list")

    return redirect("pos:counter_list")


@login_required
@require_POST
def pos_counter_toggle_active_view(request, pk):
    """
    Activate or deactivate a billing counter.
    """
    counter = get_object_or_404(POSTerminal, pk=pk)
    if not (request.user.is_superuser or request.user.is_staff) and counter.user_id != request.user.id:
        return JsonResponse({"ok": False, "error": "Permission denied."}, status=403)

    if not counter.is_active:
        allowed, limit, active_c, err_msg = check_counter_entitlement(request.user, current_counter_id=counter.id)
        if not allowed:
            return JsonResponse({"ok": False, "error": err_msg}, status=403)

    counter.is_active = not counter.is_active
    counter.save(update_fields=["is_active"])
    return JsonResponse({"ok": True, "is_active": counter.is_active, "name": counter.name})


@login_required
def pos_shifts_list_view(request):
    """
    Staff shifts & Cash drawer management view.
    """
    sessions_qs = POSSession.objects.select_related("terminal", "cashier", "closed_by").prefetch_related("cash_movements").order_by("-opened_at")
    if not (request.user.is_superuser or request.user.is_staff):
        sessions_qs = sessions_qs.filter(Q(terminal__user=request.user) | Q(cashier=request.user))

    counters = POSTerminal.objects.filter(is_active=True)
    if not (request.user.is_superuser or request.user.is_staff):
        counters = counters.filter(Q(user=request.user) | Q(assigned_staff=request.user)).distinct()

    open_shifts = sessions_qs.filter(is_open=True)
    past_shifts = sessions_qs.filter(is_open=False)[:30]

    ctx = {
        "open_shifts": open_shifts,
        "past_shifts": past_shifts,
        "counters": counters,
    }
    return render(request, "pos/shifts_list.html", ctx)


@login_required
@require_POST
def pos_open_shift_api(request):
    """
    API to start a new cashier shift session on a counter.
    """
    terminal_id = request.POST.get("terminal_id")
    opening_cash_raw = request.POST.get("opening_cash") or "0.00"

    terminal = get_object_or_404(POSTerminal, pk=terminal_id)
    # Check authorization
    is_authorized = (
        request.user.is_superuser
        or request.user.is_staff
        or terminal.user_id == request.user.id
        or terminal.assigned_staff.filter(id=request.user.id).exists()
    )
    if not is_authorized:
        return JsonResponse({"ok": False, "error": "You are not assigned to operate this counter."}, status=403)

    try:
        opening_cash = Decimal(str(opening_cash_raw))
        session = open_pos_shift(terminal, request.user, opening_cash)
        return JsonResponse({
            "ok": True,
            "session_id": session.id,
            "terminal_name": terminal.name,
            "cashier": session.cashier.username,
            "opening_cash": float(session.opening_cash),
            "opened_at": session.opened_at.strftime("%d %b %Y %H:%M"),
        })
    except Exception as exc:
        return JsonResponse({"ok": False, "error": str(exc)}, status=400)


@login_required
@require_POST
def pos_close_shift_api(request):
    """
    API to close staff shift with cash reconciliation and manager approval.
    """
    session_id = request.POST.get("session_id")
    actual_cash_raw = request.POST.get("actual_closing_cash") or "0.00"
    note = request.POST.get("closing_note", "")
    manager_note = request.POST.get("manager_approval_note", "")

    session = get_object_or_404(POSSession, pk=session_id)
    # Cashier who opened or staff/superusers can close
    is_closer = (
        session.cashier_id == request.user.id
        or request.user.is_staff
        or request.user.is_superuser
        or session.terminal.user_id == request.user.id
    )
    if not is_closer:
        return JsonResponse({"ok": False, "error": "Permission denied: cannot close another cashier shift."}, status=403)

    try:
        actual_cash = Decimal(str(actual_cash_raw))
        closed_session = close_pos_shift(session, actual_cash, request.user, note=note, manager_note=manager_note)
        return JsonResponse({
            "ok": True,
            "session_id": closed_session.id,
            "expected_cash": float(closed_session.expected_closing_cash),
            "actual_cash": float(closed_session.closing_cash),
            "difference": float(closed_session.cash_difference),
            "closed_at": closed_session.closed_at.strftime("%d %b %Y %H:%M"),
            "status": "CLOSED",
        })
    except Exception as exc:
        return JsonResponse({"ok": False, "error": str(exc)}, status=400)


@login_required
@require_POST
def pos_cash_movement_api(request):
    """
    API to record cash additions (Pay-In) or withdrawals (Pay-Out).
    """
    session_id = request.POST.get("session_id")
    movement_type = request.POST.get("movement_type")
    amount_raw = request.POST.get("amount") or "0.00"
    reason = request.POST.get("reason", "")

    session = get_object_or_404(POSSession, pk=session_id)
    try:
        amount = Decimal(str(amount_raw))
        mv = record_cash_movement(session, movement_type, amount, reason, request.user)
        recon = calculate_session_reconciliation(session)
        return JsonResponse({
            "ok": True,
            "movement_id": mv.id,
            "type": mv.movement_type,
            "amount": float(mv.amount),
            "expected_closing_cash": float(recon["expected_closing_cash"]),
        })
    except Exception as exc:
        return JsonResponse({"ok": False, "error": str(exc)}, status=400)


def pos_customer_display_view(request, terminal_id):
    """
    Dedicated customer-facing secondary/pole display screen.
    Publicly displayable on a customer-facing monitor with terminal token/isolation.
    Never exposes internal wholesale prices, costs, or sensitive data.
    """
    terminal = get_object_or_404(POSTerminal, pk=terminal_id)
    state, _ = POSCustomerDisplayState.objects.get_or_create(
        terminal=terminal,
        defaults={"welcome_message": f"Welcome to {terminal.company_name or terminal.name}"}
    )
    return render(request, "pos/customer_display.html", {
        "terminal": terminal,
        "state": state,
    })


@require_GET
def pos_customer_display_poll_api(request, terminal_id):
    """
    Polling API for customer display monitor to auto-update lines and totals in real-time.
    """
    terminal = get_object_or_404(POSTerminal, pk=terminal_id)
    state, _ = POSCustomerDisplayState.objects.get_or_create(terminal=terminal)
    return JsonResponse({
        "ok": True,
        "bill_number": state.active_bill_number,
        "customer_name": state.customer_name,
        "items_count": state.items_count,
        "items": state.items_data,
        "subtotal": float(state.subtotal),
        "discount": float(state.discount),
        "tax": float(state.tax),
        "grand_total": float(state.grand_total),
        "payment_status": state.payment_status,
        "payment_method": state.payment_method,
        "amount_paid": float(state.amount_paid),
        "change_due": float(state.change_due),
        "welcome_message": state.welcome_message,
        "updated_at": state.updated_at.strftime("%H:%M:%S"),
    })


@login_required
@require_POST
def pos_customer_display_update_api(request):
    """
    POS terminal checkout screen posts updated cart data to the customer display broadcast.
    """
    import json
    try:
        data = json.loads(request.body.decode("utf-8")) if request.body else request.POST.dict()
    except Exception:
        data = request.POST.dict()

    terminal_id = data.get("terminal_id")
    terminal = get_object_or_404(POSTerminal, pk=terminal_id)
    state = update_customer_display(terminal, data)
    return JsonResponse({"ok": True, "terminal_id": terminal.id, "status": state.payment_status})


@login_required
@require_POST
def pos_receipt_print_api(request):
    """
    ESC/POS hardware print dispatch with graceful web browser print fallback.
    """
    invoice_id = request.POST.get("invoice_id")
    terminal_id = request.POST.get("terminal_id")
    printer_type = request.POST.get("printer_type", "web")

    terminal = POSTerminal.objects.filter(pk=terminal_id).first() if terminal_id else None
    res = dispatch_receipt_print(invoice_id, terminal=terminal, printer_type=printer_type)
    from printer_config.models import PrintDocumentType
    from printer_config.services.document_resolver import DocumentTemplateResolver

    tpl = DocumentTemplateResolver.resolve(document_category=PrintDocumentType.CASH_MEMO, user=request.user)
    if isinstance(res, dict):
        if tpl:
            res["resolved_template_id"] = tpl.id
            res["resolved_template_name"] = tpl.name
        if invoice_id:
            res["fallback_print_url"] = f"/commerce/invoices/{invoice_id}/print/?doc_category=cash_memo"
        else:
            fb = res.get("fallback_print_url")
            if fb and "doc_category=" not in fb:
                sep = "&" if "?" in fb else "?"
                res["fallback_print_url"] = f"{fb}{sep}doc_category=cash_memo"
    return JsonResponse(res)
