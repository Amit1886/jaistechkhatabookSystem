from __future__ import annotations

import json
import logging
from datetime import timedelta
from decimal import Decimal
from typing import Any

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.db.models import Count, DecimalField, F, Max, Sum
from django.http import HttpRequest, JsonResponse, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods, require_POST

from accounts.roles import can_edit
from accounts.utils import render_to_pdf_bytes
from commerce.models import Invoice, Order, OrderItem, Payment, Product
from khataapp.models import Party
from portal.decorators import get_portal_user_from_session, get_portal_user_from_token, portal_login_required
from portal.models import CartItem, PaymentLink, PortalOrder, PortalPermission, PortalUser
from portal.services import (
    DEFAULT_PERMISSION_KEYS,
    create_portal_account_for_party,
    customer_portal_enabled,
    portal_base_url,
    portal_enabled,
    supplier_portal_enabled,
)

logger = logging.getLogger(__name__)


def _to_decimal(value: Any) -> Decimal:
    if isinstance(value, Decimal):
        return value
    try:
        return Decimal(str(value))
    except Exception:
        return Decimal("0.00")


def portal_home(request: HttpRequest):
    pu = get_portal_user_from_session(request)
    if pu:
        # Respect global enable/disable settings even for the home redirect.
        try:
            if not portal_enabled():
                for k in ("portal_user_id", "portal_role"):
                    try:
                        request.session.pop(k, None)
                    except Exception:
                        pass
                messages.error(request, "Portal is currently disabled.")
                return redirect("accounts:login")
            if pu.role == PortalUser.Role.CUSTOMER and not customer_portal_enabled():
                for k in ("portal_user_id", "portal_role"):
                    try:
                        request.session.pop(k, None)
                    except Exception:
                        pass
                messages.error(request, "Customer portal is currently disabled.")
                return redirect("accounts:login")
            if pu.role == PortalUser.Role.SUPPLIER and not supplier_portal_enabled():
                for k in ("portal_user_id", "portal_role"):
                    try:
                        request.session.pop(k, None)
                    except Exception:
                        pass
                messages.error(request, "Supplier portal is currently disabled.")
                return redirect("accounts:login")
        except Exception:
            pass

        if getattr(pu, "must_change_password", False):
            return redirect("portal:change_password")
        if pu.role == PortalUser.Role.SUPPLIER:
            return redirect("portal:supplier_dashboard")
        return redirect("portal:customer_dashboard")
    return redirect("accounts:login")


def portal_logout(request: HttpRequest):
    for k in ("portal_user_id", "portal_role"):
        try:
            request.session.pop(k, None)
        except Exception:
            pass
    messages.success(request, "Logged out from portal.")
    return redirect("accounts:login")


@portal_login_required()
def change_password(request: HttpRequest):
    portal_user: PortalUser = request.portal_user  # type: ignore[attr-defined]
    portal_perms = getattr(request, "portal_perms", {})

    if request.method == "POST":
        current_password = str(request.POST.get("current_password") or "")
        new_password = str(request.POST.get("new_password") or "")
        confirm_password = str(request.POST.get("confirm_password") or "")

        if not current_password or not portal_user.check_password(current_password):
            messages.error(request, "Current password is incorrect.")
            return render(request, "portal/change_password.html", {"portal_user": portal_user, "portal_perms": portal_perms})

        if len(new_password) < 8:
            messages.error(request, "New password must be at least 8 characters.")
            return render(request, "portal/change_password.html", {"portal_user": portal_user, "portal_perms": portal_perms})

        if new_password != confirm_password:
            messages.error(request, "New password and confirmation do not match.")
            return render(request, "portal/change_password.html", {"portal_user": portal_user, "portal_perms": portal_perms})

        portal_user.set_password(new_password)
        portal_user.must_change_password = False
        portal_user.save(update_fields=["password_hash", "must_change_password", "updated_at"])
        messages.success(request, "Password updated successfully.")

        if portal_user.role == PortalUser.Role.SUPPLIER:
            return redirect("portal:supplier_dashboard")
        return redirect("portal:customer_dashboard")

    return render(request, "portal/change_password.html", {"portal_user": portal_user, "portal_perms": portal_perms})


@portal_login_required(role=PortalUser.Role.CUSTOMER)
def customer_dashboard(request: HttpRequest):
    portal_user: PortalUser = request.portal_user  # type: ignore[attr-defined]
    portal_perms = getattr(request, "portal_perms", {})
    party = portal_user.party
    owner = portal_user.owner

    can_orders = portal_perms.get("place_orders", True) is not False
    can_invoices = portal_perms.get("view_invoices", True) is not False
    can_reports = portal_perms.get("view_reports", True) is not False

    orders_qs = Order.objects.filter(owner=owner, party=party, order_type__iexact="sale") if can_orders else Order.objects.none()
    total_orders = orders_qs.count() if can_orders else 0

    inv_qs = (
        Invoice.objects.filter(order__owner=owner, order__party=party, order__order_type__iexact="sale")
        .select_related("order")
        if can_invoices
        else Invoice.objects.none()
    )
    invoice_total = inv_qs.aggregate(total=Sum("amount"))["total"] if can_invoices else Decimal("0.00")
    invoice_total = invoice_total or Decimal("0.00")
    paid_total = (
        Payment.objects.filter(invoice__in=inv_qs).aggregate(total=Sum("amount")).get("total") if can_invoices else Decimal("0.00")
    )
    paid_total = paid_total or Decimal("0.00")
    outstanding = invoice_total - paid_total if can_invoices else None

    recent_invoices = inv_qs.order_by("-created_at", "-id")[:8] if can_invoices else []
    recent_payments = (
        Payment.objects.filter(invoice__in=inv_qs).select_related("invoice").order_by("-created_at", "-id")[:8] if can_invoices else []
    )
    recent_orders = orders_qs.order_by("-created_at", "-id")[:8] if can_orders else []

    return render(
        request,
        "portal/customer_dashboard.html",
        {
            "portal_user": portal_user,
            "portal_perms": portal_perms,
            "party": party,
            "total_orders": total_orders,
            "outstanding": outstanding,
            "recent_invoices": recent_invoices,
            "recent_payments": recent_payments,
            "recent_orders": recent_orders,
            "can_orders": can_orders,
            "can_invoices": can_invoices,
            "can_reports": can_reports,
        },
    )


@portal_login_required(role=PortalUser.Role.CUSTOMER)
def customer_ecommerce_dashboard(request: HttpRequest):
    portal_user: PortalUser = request.portal_user  # type: ignore[attr-defined]
    portal_perms = getattr(request, "portal_perms", {})
    party = portal_user.party
    owner = portal_user.owner

    can_orders = portal_perms.get("place_orders", True) is not False
    orders_qs = Order.objects.filter(owner=owner, party=party, order_type__iexact="sale") if can_orders else Order.objects.none()
    total_orders = orders_qs.count() if can_orders else 0
    recent_orders = orders_qs.order_by("-created_at", "-id")[:12] if can_orders else []

    cart_count = CartItem.objects.filter(portal_user=portal_user).aggregate(c=Sum("qty")).get("c") or 0 if can_orders else 0

    return render(
        request,
        "portal/customer_dashboard_ecommerce.html",
        {
            "portal_user": portal_user,
            "portal_perms": portal_perms,
            "party": party,
            "can_orders": can_orders,
            "total_orders": total_orders,
            "recent_orders": recent_orders,
            "cart_count": cart_count,
        },
    )


@portal_login_required(role=PortalUser.Role.CUSTOMER)
def customer_billing_dashboard(request: HttpRequest):
    portal_user: PortalUser = request.portal_user  # type: ignore[attr-defined]
    portal_perms = getattr(request, "portal_perms", {})
    party = portal_user.party
    owner = portal_user.owner

    can_invoices = portal_perms.get("view_invoices", True) is not False
    can_reports = portal_perms.get("view_reports", True) is not False
    can_payments = portal_perms.get("make_payments", True) is not False

    inv_qs = (
        Invoice.objects.filter(order__owner=owner, order__party=party, order__order_type__iexact="sale")
        .select_related("order")
        if can_invoices
        else Invoice.objects.none()
    )
    invoice_total = inv_qs.aggregate(total=Sum("amount"))["total"] if can_invoices else Decimal("0.00")
    invoice_total = invoice_total or Decimal("0.00")
    paid_total = (
        Payment.objects.filter(invoice__in=inv_qs).aggregate(total=Sum("amount")).get("total") if can_invoices else Decimal("0.00")
    )
    paid_total = paid_total or Decimal("0.00")
    outstanding = invoice_total - paid_total if can_invoices else None

    recent_invoices = inv_qs.order_by("-created_at", "-id")[:12] if can_invoices else []
    recent_payments = (
        Payment.objects.filter(invoice__in=inv_qs).select_related("invoice").order_by("-created_at", "-id")[:12] if can_invoices else []
    )

    return render(
        request,
        "portal/customer_dashboard_billing.html",
        {
            "portal_user": portal_user,
            "portal_perms": portal_perms,
            "party": party,
            "can_invoices": can_invoices,
            "can_reports": can_reports,
            "can_payments": can_payments,
            "outstanding": outstanding,
            "recent_invoices": recent_invoices,
            "recent_payments": recent_payments,
        },
    )


@portal_login_required(role=PortalUser.Role.SUPPLIER)
def supplier_dashboard(request: HttpRequest):
    portal_user: PortalUser = request.portal_user  # type: ignore[attr-defined]
    portal_perms = getattr(request, "portal_perms", {})
    party = portal_user.party
    owner = portal_user.owner

    can_purchase_history = portal_perms.get("view_purchase_history", True) is not False
    can_demand_trends = portal_perms.get("view_demand_trends", True) is not False
    can_invoices = portal_perms.get("view_invoices", True) is not False

    purchase_orders = (
        Order.objects.filter(owner=owner, party=party, order_type__iexact="purchase") if can_purchase_history else Order.objects.none()
    )
    total_pos = purchase_orders.count() if can_purchase_history else 0

    purchased_products = []
    demand_trends = []
    product_ids: list[int] = []
    if can_purchase_history:
        purchased_products = list(
            OrderItem.objects.filter(order__in=purchase_orders)
            .values("product_id", "product__name")
            .annotate(total_qty=Sum("qty"), last_purchase=Max("order__created_at"))
            .order_by("-last_purchase")[:20]
        )
        product_ids = [p["product_id"] for p in purchased_products if p.get("product_id")]

    if can_demand_trends and product_ids:
        since = timezone.now() - timedelta(days=30)
        demand_trends = list(
            OrderItem.objects.filter(
                order__owner=owner,
                order__order_type__iexact="sale",
                product_id__in=product_ids,
                order__created_at__gte=since,
            )
            .values("product__name")
            .annotate(qty_sold=Sum("qty"))
            .order_by("-qty_sold")[:20]
        )

    inv_qs = (
        Invoice.objects.filter(order__owner=owner, order__party=party, order__order_type__iexact="purchase").select_related("order")
        if can_invoices
        else Invoice.objects.none()
    )
    recent_invoices = inv_qs.order_by("-created_at", "-id")[:8] if can_invoices else []

    return render(
        request,
        "portal/supplier_dashboard.html",
        {
            "portal_user": portal_user,
            "portal_perms": portal_perms,
            "party": party,
            "total_purchase_orders": total_pos,
            "purchased_products": purchased_products,
            "demand_trends": demand_trends,
            "recent_invoices": recent_invoices,
            "can_purchase_history": can_purchase_history,
            "can_demand_trends": can_demand_trends,
            "can_invoices": can_invoices,
        },
    )


@portal_login_required(role=PortalUser.Role.SUPPLIER)
def supplier_purchases_dashboard(request: HttpRequest):
    portal_user: PortalUser = request.portal_user  # type: ignore[attr-defined]
    portal_perms = getattr(request, "portal_perms", {})
    party = portal_user.party
    owner = portal_user.owner

    can_purchase_history = portal_perms.get("view_purchase_history", True) is not False
    can_demand_trends = portal_perms.get("view_demand_trends", True) is not False

    purchase_orders = (
        Order.objects.filter(owner=owner, party=party, order_type__iexact="purchase") if can_purchase_history else Order.objects.none()
    )
    total_pos = purchase_orders.count() if can_purchase_history else 0
    recent_pos = purchase_orders.order_by("-created_at", "-id")[:12] if can_purchase_history else []

    purchased_products = []
    demand_trends = []
    product_ids: list[int] = []
    if can_purchase_history:
        purchased_products = list(
            OrderItem.objects.filter(order__in=purchase_orders)
            .values("product_id", "product__name")
            .annotate(total_qty=Sum("qty"), last_purchase=Max("order__created_at"))
            .order_by("-last_purchase")[:20]
        )
        product_ids = [p["product_id"] for p in purchased_products if p.get("product_id")]

    if can_demand_trends and product_ids:
        since = timezone.now() - timedelta(days=30)
        demand_trends = list(
            OrderItem.objects.filter(
                order__owner=owner,
                order__order_type__iexact="sale",
                product_id__in=product_ids,
                order__created_at__gte=since,
            )
            .values("product__name")
            .annotate(qty_sold=Sum("qty"))
            .order_by("-qty_sold")[:20]
        )

    return render(
        request,
        "portal/supplier_dashboard_purchases.html",
        {
            "portal_user": portal_user,
            "portal_perms": portal_perms,
            "party": party,
            "total_purchase_orders": total_pos,
            "recent_purchase_orders": recent_pos,
            "purchased_products": purchased_products,
            "demand_trends": demand_trends,
            "can_purchase_history": can_purchase_history,
            "can_demand_trends": can_demand_trends,
        },
    )


@portal_login_required(role=PortalUser.Role.SUPPLIER)
def supplier_billing_dashboard(request: HttpRequest):
    portal_user: PortalUser = request.portal_user  # type: ignore[attr-defined]
    portal_perms = getattr(request, "portal_perms", {})
    party = portal_user.party
    owner = portal_user.owner

    can_invoices = portal_perms.get("view_invoices", True) is not False
    can_reports = portal_perms.get("view_reports", True) is not False

    inv_qs = (
        Invoice.objects.filter(order__owner=owner, order__party=party, order__order_type__iexact="purchase").select_related("order")
        if can_invoices
        else Invoice.objects.none()
    )
    recent_invoices = inv_qs.order_by("-created_at", "-id")[:12] if can_invoices else []
    recent_payments = (
        Payment.objects.filter(invoice__in=inv_qs).select_related("invoice").order_by("-created_at", "-id")[:12] if can_invoices else []
    )

    invoice_total = inv_qs.aggregate(total=Sum("amount"))["total"] if can_invoices else Decimal("0.00")
    invoice_total = invoice_total or Decimal("0.00")
    paid_total = (
        Payment.objects.filter(invoice__in=inv_qs).aggregate(total=Sum("amount")).get("total") if can_invoices else Decimal("0.00")
    )
    paid_total = paid_total or Decimal("0.00")
    outstanding = invoice_total - paid_total if can_invoices else None

    return render(
        request,
        "portal/supplier_dashboard_billing.html",
        {
            "portal_user": portal_user,
            "portal_perms": portal_perms,
            "party": party,
            "can_invoices": can_invoices,
            "can_reports": can_reports,
            "outstanding": outstanding,
            "recent_invoices": recent_invoices,
            "recent_payments": recent_payments,
        },
    )


@portal_login_required(role=PortalUser.Role.CUSTOMER, permission="place_orders")
def catalog(request: HttpRequest):
    portal_user: PortalUser = request.portal_user  # type: ignore[attr-defined]
    portal_perms = getattr(request, "portal_perms", {})
    owner = portal_user.owner
    q = (request.GET.get("q") or "").strip()
    qs = Product.objects.filter(owner=owner).order_by("name")
    if q:
        qs = qs.filter(name__icontains=q)

    cart_count = CartItem.objects.filter(portal_user=portal_user).aggregate(c=Sum("qty")).get("c") or 0
    return render(
        request,
        "portal/catalog.html",
        {"portal_user": portal_user, "portal_perms": portal_perms, "products": qs[:200], "q": q, "cart_count": cart_count},
    )


@portal_login_required(role=PortalUser.Role.CUSTOMER, permission="place_orders")
def product_detail(request: HttpRequest, product_id: int):
    portal_user: PortalUser = request.portal_user  # type: ignore[attr-defined]
    portal_perms = getattr(request, "portal_perms", {})
    owner = portal_user.owner
    product = get_object_or_404(Product, id=product_id, owner=owner)
    in_cart = CartItem.objects.filter(portal_user=portal_user, product=product).first()
    return render(
        request,
        "portal/product_detail.html",
        {"portal_user": portal_user, "portal_perms": portal_perms, "product": product, "in_cart": in_cart},
    )


@portal_login_required(role=PortalUser.Role.CUSTOMER, permission="place_orders")
def cart_view(request: HttpRequest):
    portal_user: PortalUser = request.portal_user  # type: ignore[attr-defined]
    portal_perms = getattr(request, "portal_perms", {})
    items = (
        CartItem.objects.filter(portal_user=portal_user)
        .select_related("product")
        .order_by("-updated_at", "-id")
    )
    subtotal = Decimal("0.00")
    rows = []
    for it in items:
        price = _to_decimal(getattr(it.product, "price", 0))
        line = price * Decimal(int(it.qty or 0))
        subtotal += line
        rows.append({"item": it, "price": price, "line_total": line})

    return render(request, "portal/cart.html", {"portal_user": portal_user, "portal_perms": portal_perms, "rows": rows, "subtotal": subtotal})


@portal_login_required(role=PortalUser.Role.CUSTOMER, permission="place_orders")
def checkout(request: HttpRequest):
    portal_user: PortalUser = request.portal_user  # type: ignore[attr-defined]
    portal_perms = getattr(request, "portal_perms", {})
    owner = portal_user.owner
    party = portal_user.party

    cart_items = list(CartItem.objects.filter(portal_user=portal_user).select_related("product"))
    if not cart_items:
        messages.error(request, "Your cart is empty.")
        return redirect("portal:catalog")

    stock_issues = []
    for it in cart_items:
        prod = getattr(it, "product", None)
        if not prod:
            continue
        available = int(getattr(prod, "stock", 0) or 0)
        desired = int(it.qty or 0)
        if available <= 0:
            stock_issues.append(f"{getattr(prod, 'name', 'Item')} is out of stock.")
        elif desired > available:
            stock_issues.append(f"{getattr(prod, 'name', 'Item')}: only {available} available (requested {desired}).")
    if stock_issues:
        messages.error(request, "Cannot checkout:\n" + "\n".join(stock_issues))
        return redirect("portal:cart")

    if request.method == "POST":
        with transaction.atomic():
            order = Order.objects.create(
                owner=owner,
                party=party,
                order_type="SALE",
                status="pending",
                notes="Placed via Customer Portal",
                order_source="Customer Portal",
            )
            for it in cart_items:
                qty = int(it.qty or 0)
                if qty <= 0:
                    continue
                OrderItem.objects.create(order=order, product=it.product, qty=qty, price=getattr(it.product, "price", 0) or 0)

            order.save()

            po = PortalOrder.objects.create(
                owner=owner,
                portal_user=portal_user,
                party=party,
                commerce_order=order,
                status=PortalOrder.Status.SUBMITTED,
                total_amount=order.total_amount(),
                payload={"source": "customer_portal"},
            )

            CartItem.objects.filter(portal_user=portal_user).delete()

        messages.success(request, f"Order placed successfully (Order #{order.id}).")
        return redirect("portal:order_detail", order_id=order.id)

    # GET confirmation
    subtotal = Decimal("0.00")
    for it in cart_items:
        subtotal += _to_decimal(getattr(it.product, "price", 0)) * Decimal(int(it.qty or 0))
    return render(
        request,
        "portal/checkout.html",
        {"portal_user": portal_user, "portal_perms": portal_perms, "cart_items": cart_items, "subtotal": subtotal},
    )


@portal_login_required()
def portal_order_list(request: HttpRequest):
    portal_user: PortalUser = request.portal_user  # type: ignore[attr-defined]
    portal_perms = getattr(request, "portal_perms", {})
    party = portal_user.party
    owner = portal_user.owner

    if portal_user.role == PortalUser.Role.SUPPLIER:
        if portal_perms.get("view_purchase_history", True) is False:
            messages.error(request, "Permission denied.")
            return redirect("portal:supplier_dashboard")
        order_type = "PURCHASE"
    else:
        if portal_perms.get("place_orders", True) is False:
            messages.error(request, "Permission denied.")
            return redirect("portal:customer_dashboard")
        order_type = "SALE"

    qs = Order.objects.filter(owner=owner, party=party, order_type__iexact=order_type).order_by("-created_at", "-id")[:100]
    return render(
        request,
        "portal/order_list.html",
        {"portal_user": portal_user, "portal_perms": portal_perms, "orders": qs, "order_type": order_type},
    )


@portal_login_required()
def portal_order_detail(request: HttpRequest, order_id: int):
    portal_user: PortalUser = request.portal_user  # type: ignore[attr-defined]
    portal_perms = getattr(request, "portal_perms", {})
    party = portal_user.party
    owner = portal_user.owner
    if portal_user.role == PortalUser.Role.SUPPLIER:
        if portal_perms.get("view_purchase_history", True) is False:
            messages.error(request, "Permission denied.")
            return redirect("portal:supplier_dashboard")
    else:
        if portal_perms.get("place_orders", True) is False:
            messages.error(request, "Permission denied.")
            return redirect("portal:customer_dashboard")
    order = get_object_or_404(Order.objects.select_related("party", "warehouse"), id=order_id, owner=owner, party=party)
    items = order.items.select_related("product", "warehouse").all().order_by("id")

    acknowledgment = None
    clarification_messages = []
    delivery_schedules = []
    if portal_user.role == PortalUser.Role.SUPPLIER:
        from procurement.models import (
            PurchaseOrderAcknowledgment,
            SupplierClarificationMessage,
            SupplierDeliveryScheduleProposal,
        )
        acknowledgment, _ = PurchaseOrderAcknowledgment.objects.get_or_create(
            order=order,
            defaults={"status": PurchaseOrderAcknowledgment.AcknowledgmentStatus.PENDING},
        )
        clarification_messages = list(order.clarification_messages.all().order_by("created_at"))
        delivery_schedules = list(order.delivery_schedules.all().order_by("proposed_date"))

    return render(
        request,
        "portal/order_detail.html",
        {
            "portal_user": portal_user,
            "portal_perms": portal_perms,
            "order": order,
            "items": items,
            "acknowledgment": acknowledgment,
            "clarification_messages": clarification_messages,
            "delivery_schedules": delivery_schedules,
        },
    )


@portal_login_required(role=PortalUser.Role.SUPPLIER)
@require_POST
def supplier_acknowledge_order(request: HttpRequest, order_id: int):
    """
    Step 9: Supplier endpoint to submit formal PO acknowledgment (ACCEPT, CLARIFICATION, DECLINE).
    """
    portal_user: PortalUser = request.portal_user  # type: ignore[attr-defined]
    from procurement.purchase_order_service import PurchaseOrderService
    decision = request.POST.get("decision", "").strip()
    notes = request.POST.get("notes", "").strip()
    promised_delivery_date_raw = request.POST.get("promised_delivery_date", "").strip() or None
    promised_delivery_date = None
    if promised_delivery_date_raw:
        try:
            from django.utils.dateparse import parse_date
            promised_delivery_date = parse_date(promised_delivery_date_raw)
        except Exception:
            promised_delivery_date = None

    try:
        ack = PurchaseOrderService.supplier_acknowledge_po(
            order_id=order_id,
            portal_user=portal_user,
            decision=decision,
            notes=notes,
            promised_delivery_date=promised_delivery_date,
        )
        messages.success(request, f"Purchase Order response recorded: {ack.get_status_display()}")
    except Exception as e:
        messages.error(request, str(e))

    return redirect("portal:order_detail", order_id=order_id)


@portal_login_required(role=PortalUser.Role.SUPPLIER)
@require_POST
def supplier_propose_schedule(request: HttpRequest, order_id: int):
    """
    Step 9: Supplier endpoint to submit delivery milestone schedule proposals.
    """
    portal_user: PortalUser = request.portal_user  # type: ignore[attr-defined]
    from procurement.purchase_order_service import PurchaseOrderService
    dates = request.POST.getlist("proposed_date[]")
    qtys = request.POST.getlist("proposed_qty[]")
    labels = request.POST.getlist("milestone_label[]")

    schedules = []
    for idx, d_str in enumerate(dates):
        if d_str and idx < len(qtys) and qtys[idx]:
            schedules.append({
                "date": d_str,
                "quantity": qtys[idx],
                "label": labels[idx] if idx < len(labels) else "",
            })

    try:
        if not schedules:
            raise ValidationError("Please provide at least one valid delivery schedule entry.")
        PurchaseOrderService.supplier_propose_delivery_schedule(
            order_id=order_id,
            portal_user=portal_user,
            schedules=schedules,
        )
        messages.success(request, "Delivery schedule proposals submitted successfully.")
    except Exception as e:
        messages.error(request, str(e))

    return redirect("portal:order_detail", order_id=order_id)


@portal_login_required(role=PortalUser.Role.SUPPLIER)
@require_POST
def supplier_send_clarification(request: HttpRequest, order_id: int):
    """
    Step 9: Supplier endpoint to post a clarification message to the buyer.
    """
    portal_user: PortalUser = request.portal_user  # type: ignore[attr-defined]
    from procurement.purchase_order_service import PurchaseOrderService
    subject = request.POST.get("subject", "").strip()
    message = request.POST.get("message", "").strip()

    try:
        PurchaseOrderService.add_clarification_message(
            order_id=order_id,
            sender_role="supplier",
            message=message,
            subject=subject,
            portal_user=portal_user,
        )
        messages.success(request, "Clarification message sent to purchasing team.")
    except Exception as e:
        messages.error(request, str(e))

    return redirect("portal:order_detail", order_id=order_id)


@portal_login_required()
def portal_order_pdf(request: HttpRequest, order_id: int):
    """
    Step 9: Clean PDF generation for Purchase Order.
    """
    portal_user: PortalUser = request.portal_user  # type: ignore[attr-defined]
    party = portal_user.party
    owner = portal_user.owner

    order = get_object_or_404(
        Order.objects.select_related("party", "warehouse", "owner"),
        id=order_id,
        owner=owner,
        party=party,
    )
    items = order.items.select_related("product", "warehouse").all().order_by("id")
    ack = getattr(order, "acknowledgment", None)

    pdf_bytes = render_to_pdf_bytes(
        "portal/order_pdf.html",
        {
            "order": order,
            "items": items,
            "party": party,
            "owner": owner,
            "acknowledgment": ack,
            "generated_at": timezone.now(),
        },
        request=request,
    )
    if not pdf_bytes:
        return render(
            request,
            "portal/order_pdf.html",
            {
                "order": order,
                "items": items,
                "party": party,
                "owner": owner,
                "acknowledgment": ack,
                "generated_at": timezone.now(),
            },
        )

    resp = HttpResponse(pdf_bytes, content_type="application/pdf")
    resp["Content-Disposition"] = f'inline; filename="PO_{order.invoice_number or order.id}.pdf"'
    return resp



@portal_login_required(permission="view_invoices")
def portal_invoice_list(request: HttpRequest):
    portal_user: PortalUser = request.portal_user  # type: ignore[attr-defined]
    portal_perms = getattr(request, "portal_perms", {})
    party = portal_user.party
    owner = portal_user.owner
    if portal_user.role == PortalUser.Role.SUPPLIER:
        qs = Invoice.objects.filter(order__owner=owner, order__party=party, order__order_type__iexact="purchase")
    else:
        qs = Invoice.objects.filter(order__owner=owner, order__party=party, order__order_type__iexact="sale")
    invoices = qs.select_related("order").order_by("-created_at", "-id")[:100]
    return render(
        request,
        "portal/invoice_list.html",
        {"portal_user": portal_user, "portal_perms": portal_perms, "invoices": invoices},
    )


@portal_login_required(permission="view_invoices")
def portal_invoice_detail(request: HttpRequest, invoice_id: int):
    portal_user: PortalUser = request.portal_user  # type: ignore[attr-defined]
    portal_perms = getattr(request, "portal_perms", {})
    party = portal_user.party
    owner = portal_user.owner
    invoice = get_object_or_404(Invoice.objects.select_related("order", "order__party").prefetch_related("payments"), id=invoice_id, order__owner=owner, order__party=party)
    items = invoice.order.items.select_related("product").all().order_by("id")
    payments = invoice.payments.all().order_by("-created_at", "-id")
    paid_total = payments.aggregate(total=Sum("amount"))["total"] or Decimal("0.00")
    balance = (invoice.amount or Decimal("0.00")) - paid_total

    can_pay = portal_user.role == PortalUser.Role.CUSTOMER and portal_perms.get("make_payments", True) is not False and balance > 0
    pay_url = ""
    if can_pay:
        pl = (
            PaymentLink.objects.filter(invoice=invoice, status__in=[PaymentLink.Status.CREATED, PaymentLink.Status.OPENED])
            .order_by("-created_at", "-id")
            .first()
        )
        if not pl:
            pl = PaymentLink.objects.create(
                owner=owner,
                invoice=invoice,
                portal_user=portal_user,
                token=secrets_token(),
                amount=invoice.amount or Decimal("0.00"),
                status=PaymentLink.Status.CREATED,
                expires_at=timezone.now() + timedelta(days=7),
            )
        pay_url = request.build_absolute_uri(reverse("portal:pay", args=[pl.token]))
    return render(
        request,
        "portal/invoice_detail.html",
        {
            "portal_user": portal_user,
            "portal_perms": portal_perms,
            "invoice": invoice,
            "items": items,
            "payments": payments,
            "paid_total": paid_total,
            "balance": balance,
            "pay_url": pay_url,
            "can_pay": can_pay,
        },
    )


@portal_login_required(permission="view_invoices")
def portal_payment_list(request: HttpRequest):
    portal_user: PortalUser = request.portal_user  # type: ignore[attr-defined]
    portal_perms = getattr(request, "portal_perms", {})
    party = portal_user.party
    owner = portal_user.owner

    order_type = "purchase" if portal_user.role == PortalUser.Role.SUPPLIER else "sale"
    inv_qs = Invoice.objects.filter(order__owner=owner, order__party=party, order__order_type__iexact=order_type)
    payments = (
        Payment.objects.select_related("invoice", "invoice__order")
        .filter(invoice__in=inv_qs)
        .order_by("-created_at", "-id")[:200]
    )
    return render(
        request,
        "portal/payment_list.html",
        {"portal_user": portal_user, "portal_perms": portal_perms, "payments": payments},
    )


@portal_login_required(permission="view_reports")
def portal_reports(request: HttpRequest):
    portal_user: PortalUser = request.portal_user  # type: ignore[attr-defined]
    portal_perms = getattr(request, "portal_perms", {})

    if portal_perms.get("view_invoices", True) is False:
        messages.error(request, "Invoice access is disabled for this portal account.")
        if portal_user.role == PortalUser.Role.SUPPLIER:
            return redirect("portal:supplier_dashboard")
        return redirect("portal:customer_dashboard")

    party = portal_user.party
    owner = portal_user.owner
    order_type = "purchase" if portal_user.role == PortalUser.Role.SUPPLIER else "sale"

    invoices = (
        Invoice.objects.select_related("order")
        .filter(order__owner=owner, order__party=party, order__order_type__iexact=order_type)
        .order_by("-created_at", "-id")[:100]
    )
    return render(
        request,
        "portal/reports.html",
        {"portal_user": portal_user, "portal_perms": portal_perms, "invoices": invoices},
    )


@portal_login_required(permission="view_reports")
def portal_invoice_pdf(request: HttpRequest, invoice_id: int):
    portal_user: PortalUser = request.portal_user  # type: ignore[attr-defined]
    portal_perms = getattr(request, "portal_perms", {})

    if portal_perms.get("view_invoices", True) is False:
        messages.error(request, "Invoice access is disabled for this portal account.")
        if portal_user.role == PortalUser.Role.SUPPLIER:
            return redirect("portal:supplier_dashboard")
        return redirect("portal:customer_dashboard")

    party = portal_user.party
    owner = portal_user.owner
    order_type = "purchase" if portal_user.role == PortalUser.Role.SUPPLIER else "sale"

    invoice = get_object_or_404(
        Invoice.objects.select_related("order", "order__party"),
        id=invoice_id,
        order__owner=owner,
        order__party=party,
        order__order_type__iexact=order_type,
    )
    order = invoice.order
    items = order.items.select_related("product").all().order_by("id")

    subtotal = order.subtotal_amount()
    discount = order.discount_amount or Decimal("0.00")
    sundry = order.bill_sundry_total()
    tax = order.tax_amount or Decimal("0.00")
    total = order.total_amount()

    is_gst = (invoice.gst_type or "").upper() == "GST" and (order.tax_percent or Decimal("0.00")) > 0
    cgst = sgst = igst = Decimal("0.00")
    if is_gst:
        cgst = (tax / Decimal("2")).quantize(Decimal("0.01"))
        sgst = tax - cgst

    context = {
        "invoice": invoice,
        "order": order,
        "party": order.party,
        "items": items,
        "subtotal": subtotal,
        "discount": discount,
        "sundry": sundry,
        "tax": tax,
        "total": total,
        "is_gst": is_gst,
        "cgst": cgst,
        "sgst": sgst,
        "igst": igst,
        "hide_sidebar": True,
        "hide_actions": True,
    }
    pdf_bytes = render_to_pdf_bytes("commerce/invoice_pdf.html", context, request=request)
    if not pdf_bytes:
        return HttpResponse("PDF renderer unavailable", status=501, content_type="text/plain")

    filename = f"invoice_{invoice.number or invoice.id}.pdf"
    resp = HttpResponse(pdf_bytes, content_type="application/pdf")
    resp["Content-Disposition"] = f'attachment; filename="{filename}"'
    return resp


def secrets_token() -> str:
    import secrets

    return secrets.token_hex(32)


@require_http_methods(["GET", "POST"])
def payment_link_view(request: HttpRequest, token: str):
    link = get_object_or_404(PaymentLink.objects.select_related("invoice", "invoice__order", "invoice__order__party"), token=token)

    # Expiry handling
    try:
        if link.expires_at and timezone.now() > link.expires_at and link.status not in {PaymentLink.Status.PAID, PaymentLink.Status.EXPIRED}:
            link.status = PaymentLink.Status.EXPIRED
            link.save(update_fields=["status"])
    except Exception:
        pass

    # Mark opened
    if link.status == PaymentLink.Status.CREATED:
        link.status = PaymentLink.Status.OPENED
        link.save(update_fields=["status"])

    invoice = link.invoice
    order = invoice.order
    if not link.owner_id or order.owner_id != link.owner_id:
        # A public token must never bridge two merchants, even if legacy data
        # was created incorrectly.
        return HttpResponse("Payment link is unavailable.", status=404)
    party = order.party
    items = order.items.select_related("product").all().order_by("id")
    payments = invoice.payments.all().order_by("-created_at", "-id")
    paid_total = payments.aggregate(total=Sum("amount"))["total"] or Decimal("0.00")
    balance = (invoice.amount or Decimal("0.00")) - paid_total

    gateway_intent = None
    # A POST creates a server-bound gateway intent.  It cannot record payment.
    if request.method == "POST":
        if link.status in {PaymentLink.Status.EXPIRED, PaymentLink.Status.PAID}:
            messages.error(request, "This payment link is not payable.")
            return redirect(request.path)

        if balance <= 0:
            messages.info(request, "Invoice is already paid.")
            return redirect(request.path)
        amount = _to_decimal(link.amount or invoice.amount or 0)
        if amount <= 0 or amount > balance:
            messages.error(request, "This payment link amount is no longer valid. Please request a new link.")
            return redirect(request.path)
        from payments.services.payment_orchestrator import UniversalPaymentOrchestrator
        try:
            checkout_res = UniversalPaymentOrchestrator.initiate_checkout(
                amount=amount,
                invoice=invoice,
                order=order,
                user=link.owner,
                channel="payment_links",
                idempotency_key=f"PAYLINK-{link.id}-{link.token}",
            )
            from payments.models import PaymentTransaction
            txn = PaymentTransaction.objects.get(id=checkout_res["transaction_id"])
            gateway_intent = checkout_res.get("raw_response", {})
            txn.payload = {**(txn.payload or {}), "payment_link_id": link.id}
            txn.save(update_fields=["payload"])
            link.provider, link.reference = checkout_res["provider"], txn.gateway_order_id
            link.save(update_fields=["provider", "reference"])
        except Exception as exc:
            messages.error(request, str(exc))
            return redirect(request.path)

    return render(
        request,
        "portal/payment_link.html",
        {"link": link, "invoice": invoice, "order": order, "party": party, "items": items, "paid_total": paid_total, "balance": balance, "upi_link": invoice.payment_link or "", "gateway_intent": gateway_intent, "gateway_intent_json": json.dumps(gateway_intent) if gateway_intent else ""},
    )


@require_POST
def payment_link_gateway_callback(request: HttpRequest, token: str):
    """
    Validate browser checkout proof dynamically across all supported gateway providers.
    Inbound webhook remains the authoritative ledger settlement source.
    """
    link = get_object_or_404(PaymentLink.objects.select_related("invoice__order"), token=token)
    if link.owner_id != link.invoice.order.owner_id:
        return JsonResponse({"ok": False}, status=404)

    from payments.models import PaymentTransaction
    # Resolve the latest transaction associated with this invoice, owner, and payment link
    txn = (
        PaymentTransaction.objects.filter(
            invoice=link.invoice,
            user=link.owner,
        )
        .order_by("-id")
        .first()
    )
    if not txn:
        return JsonResponse({"ok": False, "detail": "Payment intent not found."}, status=404)

    provider = txn.provider or link.provider or "razorpay"

    # 1. Razorpay checkout callback verification
    if provider == "razorpay":
        order_id = request.POST.get("razorpay_order_id") or txn.gateway_order_id
        payment_id = request.POST.get("razorpay_payment_id", "")
        signature = request.POST.get("razorpay_signature", "")

        if not payment_id or not signature:
            return JsonResponse({"ok": False, "detail": "Missing Razorpay callback parameters."}, status=400)

        # Validate adapter signature
        if txn.gateway_config:
            from payments.services.gateway_manager import instantiate_adapter
            adapter = instantiate_adapter(txn.gateway_config)
            is_valid = adapter.verify_payment_signature({
                "razorpay_order_id": order_id,
                "razorpay_payment_id": payment_id,
                "razorpay_signature": signature,
            })
            if not is_valid:
                return JsonResponse({"ok": False, "detail": "Payment callback verification failed."}, status=400)
            txn.provider_payment_id = str(payment_id)
            txn.save(update_fields=["provider_payment_id"])
        else:
            # Fallback legacy settlement bridge
            from payments.services.settlement import PaymentError, record_browser_signature
            try:
                record_browser_signature(
                    transaction_id=txn.id,
                    owner=link.owner,
                    order_id=order_id,
                    payment_id=payment_id,
                    signature=signature,
                )
            except PaymentError:
                return JsonResponse({"ok": False, "detail": "Payment callback verification failed."}, status=400)

        return JsonResponse({"ok": True, "payment_pending": True, "provider": provider})

    # 2. Multi-provider generic browser verification (PhonePe, Paytm, PayU, Cashfree)
    if txn.gateway_config:
        from payments.services.gateway_manager import instantiate_adapter
        adapter = instantiate_adapter(txn.gateway_config)
        callback_params = request.POST.dict()
        try:
            is_valid = adapter.verify_payment_signature(callback_params)
            if is_valid:
                # Capture provider payment id if present
                p_pay_id = (
                    callback_params.get("transactionId")
                    or callback_params.get("txnId")
                    or callback_params.get("mihpayid")
                    or callback_params.get("payment_id")
                    or callback_params.get("cf_payment_id")
                    or ""
                )
                if p_pay_id:
                    txn.provider_payment_id = str(p_pay_id)
                    txn.save(update_fields=["provider_payment_id"])
                return JsonResponse({"ok": True, "payment_pending": True, "provider": provider})
            else:
                return JsonResponse({"ok": False, "detail": f"Signature verification failed for {provider}."}, status=400)
        except Exception as exc:
            return JsonResponse({"ok": False, "detail": str(exc)}, status=400)

    return JsonResponse({"ok": False, "detail": "Gateway configuration not found."}, status=404)


@require_http_methods(["GET"])
def payment_link_invoice_pdf(request: HttpRequest, token: str):
    """
    Public invoice PDF download for a PaymentLink token.

    This is used for sharing invoice PDFs over WhatsApp/SMS without requiring portal login.
    """
    link = get_object_or_404(PaymentLink.objects.select_related("invoice", "invoice__order", "invoice__order__party"), token=token)
    invoice = link.invoice
    order = invoice.order
    items = order.items.select_related("product").all().order_by("id")

    subtotal = order.subtotal_amount()
    discount = order.discount_amount or Decimal("0.00")
    sundry = order.bill_sundry_total()
    tax = order.tax_amount or Decimal("0.00")
    total = order.total_amount()

    is_gst = (invoice.gst_type or "").upper() == "GST" and (order.tax_percent or Decimal("0.00")) > 0
    cgst = sgst = igst = Decimal("0.00")
    if is_gst:
        cgst = (tax / Decimal("2")).quantize(Decimal("0.01"))
        sgst = tax - cgst

    context = {
        "invoice": invoice,
        "order": order,
        "party": order.party,
        "items": items,
        "subtotal": subtotal,
        "discount": discount,
        "sundry": sundry,
        "tax": tax,
        "total": total,
        "is_gst": is_gst,
        "cgst": cgst,
        "sgst": sgst,
        "igst": igst,
        "hide_sidebar": True,
        "hide_actions": True,
    }
    pdf_bytes = render_to_pdf_bytes("commerce/invoice_pdf.html", context, request=request)
    if not pdf_bytes:
        return HttpResponse("PDF renderer unavailable", status=501, content_type="text/plain")

    filename = f"invoice_{invoice.number or invoice.id}.pdf"
    resp = HttpResponse(pdf_bytes, content_type="application/pdf")
    resp["Content-Disposition"] = f'attachment; filename="{filename}"'
    return resp


# -------------------- Portal API --------------------

@csrf_exempt
@require_POST
def api_portal_login(request: HttpRequest):
    try:
        payload = json.loads(request.body.decode("utf-8"))
    except Exception:
        return JsonResponse({"ok": False, "error": "Invalid JSON"}, status=400)

    username = str(payload.get("username") or "").strip()
    password = str(payload.get("password") or "").strip()
    role = str(payload.get("role") or "").strip().lower()
    if role not in {PortalUser.Role.CUSTOMER, PortalUser.Role.SUPPLIER}:
        role = PortalUser.Role.CUSTOMER

    try:
        if not portal_enabled():
            return JsonResponse({"ok": False, "error": "Portal is disabled"}, status=403)
        if role == PortalUser.Role.CUSTOMER and not customer_portal_enabled():
            return JsonResponse({"ok": False, "error": "Customer portal is disabled"}, status=403)
        if role == PortalUser.Role.SUPPLIER and not supplier_portal_enabled():
            return JsonResponse({"ok": False, "error": "Supplier portal is disabled"}, status=403)
    except Exception:
        pass

    if not username or not password:
        return JsonResponse({"ok": False, "error": "Missing username/password"}, status=400)

    pu = PortalUser.objects.select_related("party", "owner").filter(username__iexact=username, role=role).first()
    if not pu or not pu.is_active:
        return JsonResponse({"ok": False, "error": "Invalid credentials"}, status=401)
    if not pu.check_password(password):
        return JsonResponse({"ok": False, "error": "Invalid credentials"}, status=401)

    token = pu.issue_api_token(rotate=True)
    pu.api_token_last_used_at = timezone.now()
    pu.save(update_fields=["api_token_last_used_at"])
    return JsonResponse(
        {
            "ok": True,
            "token": token,
            "role": pu.role,
            "must_change_password": bool(getattr(pu, "must_change_password", False)),
            "party": {"id": pu.party_id, "name": pu.party.name},
        }
    )


def _portal_user_for_api(request: HttpRequest) -> PortalUser | None:
    return get_portal_user_from_session(request) or get_portal_user_from_token(request)


def _api_perm_allowed(portal_user: PortalUser, key: str) -> bool:
    try:
        for p in portal_user.permissions.all():
            if str(p.key) == key:
                return bool(p.allowed)
    except Exception:
        pass
    return True


@csrf_exempt
@require_POST
def api_cart_add(request: HttpRequest):
    pu = _portal_user_for_api(request)
    if not pu:
        return JsonResponse({"ok": False, "error": "Unauthorized"}, status=401)
    if pu.role != PortalUser.Role.CUSTOMER:
        return JsonResponse({"ok": False, "error": "Only customers can order"}, status=403)
    try:
        if not portal_enabled() or not customer_portal_enabled():
            return JsonResponse({"ok": False, "error": "Customer portal is disabled"}, status=403)
    except Exception:
        pass
    if not _api_perm_allowed(pu, "place_orders"):
        return JsonResponse({"ok": False, "error": "Permission denied"}, status=403)

    try:
        payload = json.loads(request.body.decode("utf-8"))
    except Exception:
        payload = {}
    product_id = payload.get("product_id")
    qty = int(payload.get("qty") or 1)
    qty = max(qty, 1)

    product = Product.objects.filter(id=product_id, owner=pu.owner).first()
    if not product:
        return JsonResponse({"ok": False, "error": "Product not found"}, status=404)

    available = int(getattr(product, "stock", 0) or 0)
    if available <= 0:
        return JsonResponse({"ok": False, "error": "Out of stock"}, status=400)
    if qty > available:
        qty = available

    obj, _ = CartItem.objects.get_or_create(portal_user=pu, product=product, defaults={"qty": qty})
    if obj.qty != qty:
        obj.qty = qty
        obj.save(update_fields=["qty", "updated_at"])

    total_qty = CartItem.objects.filter(portal_user=pu).aggregate(c=Sum("qty")).get("c") or 0
    return JsonResponse({"ok": True, "cart_qty": total_qty, "qty": int(obj.qty or 0), "stock": available})


@csrf_exempt
@require_POST
def api_cart_update(request: HttpRequest):
    pu = _portal_user_for_api(request)
    if not pu:
        return JsonResponse({"ok": False, "error": "Unauthorized"}, status=401)
    if pu.role != PortalUser.Role.CUSTOMER:
        return JsonResponse({"ok": False, "error": "Only customers can order"}, status=403)
    try:
        if not portal_enabled() or not customer_portal_enabled():
            return JsonResponse({"ok": False, "error": "Customer portal is disabled"}, status=403)
    except Exception:
        pass
    if not _api_perm_allowed(pu, "place_orders"):
        return JsonResponse({"ok": False, "error": "Permission denied"}, status=403)

    try:
        payload = json.loads(request.body.decode("utf-8"))
    except Exception:
        return JsonResponse({"ok": False, "error": "Invalid JSON"}, status=400)

    items = payload.get("items") or []
    if not isinstance(items, list):
        return JsonResponse({"ok": False, "error": "items must be a list"}, status=400)

    updated = 0
    removed = 0
    clamped = 0
    for it in items:
        if not isinstance(it, dict):
            continue
        pid = it.get("product_id")
        qty = int(it.get("qty") or 0)
        ci = CartItem.objects.filter(portal_user=pu, product_id=pid).first()
        if not ci:
            continue
        if qty <= 0:
            ci.delete()
            removed += 1
        else:
            available = int(getattr(ci.product, "stock", 0) or 0)
            if available <= 0:
                ci.delete()
                removed += 1
                continue
            if qty > available:
                qty = available
                clamped += 1
            if ci.qty != qty:
                ci.qty = qty
                ci.save(update_fields=["qty", "updated_at"])
                updated += 1

    total_qty = CartItem.objects.filter(portal_user=pu).aggregate(c=Sum("qty")).get("c") or 0
    return JsonResponse({"ok": True, "updated": updated, "removed": removed, "clamped": clamped, "cart_qty": total_qty})


@csrf_exempt
@require_POST
def api_cart_clear(request: HttpRequest):
    pu = _portal_user_for_api(request)
    if not pu:
        return JsonResponse({"ok": False, "error": "Unauthorized"}, status=401)
    try:
        if pu.role == PortalUser.Role.CUSTOMER and (not portal_enabled() or not customer_portal_enabled()):
            return JsonResponse({"ok": False, "error": "Customer portal is disabled"}, status=403)
        if pu.role == PortalUser.Role.SUPPLIER and (not portal_enabled() or not supplier_portal_enabled()):
            return JsonResponse({"ok": False, "error": "Supplier portal is disabled"}, status=403)
    except Exception:
        pass
    if pu.role == PortalUser.Role.CUSTOMER and not _api_perm_allowed(pu, "place_orders"):
        return JsonResponse({"ok": False, "error": "Permission denied"}, status=403)
    CartItem.objects.filter(portal_user=pu).delete()
    return JsonResponse({"ok": True})


@require_http_methods(["GET"])
def api_products(request: HttpRequest):
    pu = _portal_user_for_api(request)
    if not pu:
        return JsonResponse({"ok": False, "error": "Unauthorized"}, status=401)
    if pu.role != PortalUser.Role.CUSTOMER:
        return JsonResponse({"ok": False, "error": "Only customers can browse products"}, status=403)
    try:
        if not portal_enabled() or not customer_portal_enabled():
            return JsonResponse({"ok": False, "error": "Customer portal is disabled"}, status=403)
    except Exception:
        pass
    if not _api_perm_allowed(pu, "place_orders"):
        return JsonResponse({"ok": False, "error": "Permission denied"}, status=403)

    q = str(request.GET.get("q") or "").strip()
    qs = Product.objects.filter(owner=pu.owner).order_by("name")
    if q:
        qs = qs.filter(name__icontains=q)

    products = []
    for p in qs[:200]:
        image_url = ""
        try:
            if getattr(p, "image", None):
                image_url = request.build_absolute_uri(p.image.url)
        except Exception:
            image_url = ""
        products.append(
            {
                "id": p.id,
                "name": p.name,
                "sku": getattr(p, "sku", "") or "",
                "price": str(getattr(p, "price", "0") or "0"),
                "stock": int(getattr(p, "stock", 0) or 0),
                "unit": getattr(p, "unit", "") or "",
                "gst_rate": str(getattr(p, "gst_rate", "0") or "0"),
                "description": getattr(p, "description", "") or "",
                "image_url": image_url,
            }
        )
    return JsonResponse({"ok": True, "products": products})


@require_http_methods(["GET"])
def api_cart_get(request: HttpRequest):
    pu = _portal_user_for_api(request)
    if not pu:
        return JsonResponse({"ok": False, "error": "Unauthorized"}, status=401)
    if pu.role != PortalUser.Role.CUSTOMER:
        return JsonResponse({"ok": False, "error": "Only customers can order"}, status=403)
    try:
        if not portal_enabled() or not customer_portal_enabled():
            return JsonResponse({"ok": False, "error": "Customer portal is disabled"}, status=403)
    except Exception:
        pass
    if not _api_perm_allowed(pu, "place_orders"):
        return JsonResponse({"ok": False, "error": "Permission denied"}, status=403)

    items = (
        CartItem.objects.filter(portal_user=pu)
        .select_related("product")
        .order_by("id")
    )
    rows = []
    subtotal = Decimal("0.00")
    total_qty = 0
    for it in items:
        prod = it.product
        qty = int(it.qty or 0)
        price = _to_decimal(getattr(prod, "price", 0))
        line_total = price * Decimal(qty)
        subtotal += line_total
        total_qty += qty
        rows.append(
            {
                "product_id": prod.id,
                "name": prod.name,
                "price": str(price),
                "qty": qty,
                "line_total": str(line_total),
                "stock": int(getattr(prod, "stock", 0) or 0),
            }
        )
    return JsonResponse({"ok": True, "items": rows, "subtotal": str(subtotal), "cart_qty": total_qty})


@csrf_exempt
@require_POST
def api_checkout(request: HttpRequest):
    pu = _portal_user_for_api(request)
    if not pu:
        return JsonResponse({"ok": False, "error": "Unauthorized"}, status=401)
    if pu.role != PortalUser.Role.CUSTOMER:
        return JsonResponse({"ok": False, "error": "Only customers can checkout"}, status=403)
    try:
        if not portal_enabled() or not customer_portal_enabled():
            return JsonResponse({"ok": False, "error": "Customer portal is disabled"}, status=403)
    except Exception:
        pass
    if not _api_perm_allowed(pu, "place_orders"):
        return JsonResponse({"ok": False, "error": "Permission denied"}, status=403)

    cart_items = list(CartItem.objects.filter(portal_user=pu).select_related("product"))
    if not cart_items:
        return JsonResponse({"ok": False, "error": "Cart is empty"}, status=400)

    stock_issues = []
    for it in cart_items:
        prod = getattr(it, "product", None)
        if not prod:
            continue
        available = int(getattr(prod, "stock", 0) or 0)
        desired = int(it.qty or 0)
        if available <= 0:
            stock_issues.append(f"{getattr(prod, 'name', 'Item')} is out of stock.")
        elif desired > available:
            stock_issues.append(f"{getattr(prod, 'name', 'Item')}: only {available} available (requested {desired}).")
    if stock_issues:
        return JsonResponse({"ok": False, "error": "Insufficient stock", "details": stock_issues}, status=400)

    with transaction.atomic():
        order = Order.objects.create(
            owner=pu.owner,
            party=pu.party,
            order_type="SALE",
            status="pending",
            notes="Placed via Customer Portal API",
            order_source="Customer Portal",
        )
        for it in cart_items:
            qty = int(it.qty or 0)
            if qty <= 0:
                continue
            OrderItem.objects.create(order=order, product=it.product, qty=qty, price=getattr(it.product, "price", 0) or 0)
        order.save()
        PortalOrder.objects.create(
            owner=pu.owner,
            portal_user=pu,
            party=pu.party,
            commerce_order=order,
            status=PortalOrder.Status.SUBMITTED,
            total_amount=order.total_amount(),
            payload={"source": "customer_portal_api"},
        )
        CartItem.objects.filter(portal_user=pu).delete()

    return JsonResponse({"ok": True, "order_id": order.id})


@require_http_methods(["GET"])
def api_orders(request: HttpRequest):
    pu = _portal_user_for_api(request)
    if not pu:
        return JsonResponse({"ok": False, "error": "Unauthorized"}, status=401)
    try:
        if not portal_enabled():
            return JsonResponse({"ok": False, "error": "Portal is disabled"}, status=403)
    except Exception:
        pass

    if pu.role == PortalUser.Role.SUPPLIER:
        if not _api_perm_allowed(pu, "view_purchase_history"):
            return JsonResponse({"ok": False, "error": "Permission denied"}, status=403)
        order_type = "PURCHASE"
    else:
        if not _api_perm_allowed(pu, "place_orders"):
            return JsonResponse({"ok": False, "error": "Permission denied"}, status=403)
        order_type = "SALE"

    qs = (
        Order.objects.filter(owner=pu.owner, party=pu.party, order_type__iexact=order_type)
        .annotate(
            total=Sum(
                F("items__qty") * F("items__price"),
                output_field=DecimalField(max_digits=14, decimal_places=2),
            )
        )
        .order_by("-created_at", "-id")[:100]
    )
    data = []
    for o in qs:
        data.append(
            {
                "id": o.id,
                "status": o.status,
                "order_type": o.order_type,
                "created_at": o.created_at.isoformat() if getattr(o, "created_at", None) else "",
                "total": str(getattr(o, "total", "") or "0.00"),
            }
        )
    return JsonResponse({"ok": True, "orders": data})


@require_http_methods(["GET"])
def api_invoices(request: HttpRequest):
    pu = _portal_user_for_api(request)
    if not pu:
        return JsonResponse({"ok": False, "error": "Unauthorized"}, status=401)
    try:
        if not portal_enabled():
            return JsonResponse({"ok": False, "error": "Portal is disabled"}, status=403)
    except Exception:
        pass
    if not _api_perm_allowed(pu, "view_invoices"):
        return JsonResponse({"ok": False, "error": "Permission denied"}, status=403)

    order_type = "purchase" if pu.role == PortalUser.Role.SUPPLIER else "sale"
    qs = (
        Invoice.objects.select_related("order")
        .filter(order__owner=pu.owner, order__party=pu.party, order__order_type__iexact=order_type)
        .order_by("-created_at", "-id")[:100]
    )
    invoices = []
    for inv in qs:
        invoices.append(
            {
                "id": inv.id,
                "number": inv.number,
                "status": inv.status,
                "amount": str(inv.amount or "0.00"),
                "created_at": inv.created_at.isoformat() if getattr(inv, "created_at", None) else "",
                "order_id": getattr(inv.order, "id", None),
            }
        )
    return JsonResponse({"ok": True, "invoices": invoices})


# -------------------- ERP-side management --------------------

@login_required
def manage_customers(request: HttpRequest):
    return _manage_list(request, party_type="customer", page_title="Customer Portal")


@login_required
def manage_suppliers(request: HttpRequest):
    return _manage_list(request, party_type="supplier", page_title="Supplier Portal")


def _manage_list(request: HttpRequest, *, party_type: str, page_title: str):
    if not can_edit(request.user):
        messages.error(request, "Permission denied: view-only role cannot manage portal access.")
        return redirect("accounts:dashboard")

    q = (request.GET.get("q") or "").strip()
    qs = Party.objects.filter(party_type=party_type)
    if not (request.user.is_staff or request.user.is_superuser):
        qs = qs.filter(owner=request.user)
    if q:
        qs = qs.filter(name__icontains=q)

    parties = qs.select_related("owner", "portal_account").order_by("-created_at", "-id")[:200]
    portal_map = {p.id: getattr(p, "portal_account", None) for p in parties}

    portal_globally_enabled = True
    portal_role_enabled = True
    try:
        portal_globally_enabled = bool(portal_enabled())
        portal_role_enabled = bool(customer_portal_enabled() if party_type == "customer" else supplier_portal_enabled())
    except Exception:
        portal_globally_enabled = True
        portal_role_enabled = True

    total_parties = qs.count()
    portal_users_active = sum(1 for p in parties if portal_map.get(p.id) and getattr(portal_map[p.id], "is_active", False))
    pending_invites = sum(1 for p in parties if not portal_map.get(p.id))
    self_service_enabled = total_parties if (portal_globally_enabled and portal_role_enabled) else 0

    kpis = {
        "total_parties": total_parties,
        "portal_users_active": portal_users_active,
        "pending_invites": pending_invites,
        "self_service_enabled": self_service_enabled,
    }
    return render(
        request,
        "portal/manage_list.html",
        {
            "page_title": page_title,
            "party_type": party_type,
            "q": q,
            "parties": parties,
            "portal_map": portal_map,
            "portal_globally_enabled": portal_globally_enabled,
            "portal_role_enabled": portal_role_enabled,
            "kpis": kpis,
        },
    )


@login_required
def manage_party_portal(request: HttpRequest, party_id: int):
    party = get_object_or_404(Party.objects.select_related("owner"), id=party_id)
    if not can_edit(request.user):
        messages.error(request, "Permission denied.")
        return redirect("accounts:dashboard")
    if not (request.user.is_staff or request.user.is_superuser) and party.owner_id != request.user.id:
        messages.error(request, "Permission denied.")
        return redirect("accounts:dashboard")

    desired_role = PortalUser.Role.SUPPLIER if (party.party_type or "").lower() == "supplier" else PortalUser.Role.CUSTOMER
    portal_globally_enabled = True
    portal_role_enabled = True
    try:
        portal_globally_enabled = bool(portal_enabled())
        portal_role_enabled = bool(customer_portal_enabled() if desired_role == PortalUser.Role.CUSTOMER else supplier_portal_enabled())
    except Exception:
        portal_globally_enabled = True
        portal_role_enabled = True

    portal_user = (
        PortalUser.objects.filter(party=party)
        .select_related("party", "owner")
        .prefetch_related("permissions")
        .first()
    )

    effective_role = portal_user.role if portal_user else desired_role
    perm_keys = list(DEFAULT_PERMISSION_KEYS.get(effective_role, []))
    perm_map: dict[str, bool] = {}
    if portal_user:
        try:
            perm_map = {str(p.key): bool(p.allowed) for p in portal_user.permissions.all()}
        except Exception:
            perm_map = {}

    new_password = ""
    try:
        if request.session.get("portal_temp_party_id") == party.id:
            new_password = str(request.session.get("portal_temp_password") or "")
            request.session.pop("portal_temp_party_id", None)
            request.session.pop("portal_temp_password", None)
    except Exception:
        new_password = ""

    if request.method == "POST":
        action = (request.POST.get("action") or "").strip()

        if action in {"create", "reset_password", "send_welcome"}:
            if not portal_globally_enabled or not portal_role_enabled:
                messages.error(request, "Portal is disabled in Settings.")
                return redirect(request.path)
            res = create_portal_account_for_party(party, created_by=request.user, rotate_password=(action != "create"))
            portal_user = res.portal_user if res else portal_user
            new_password = (res.plain_password if res else "") or ""
            if portal_user:
                if action == "create":
                    messages.success(request, "Portal access created.")
                else:
                    messages.success(request, "Password reset + Welcome kit sent (best-effort).")
            if new_password:
                try:
                    request.session["portal_temp_party_id"] = party.id
                    request.session["portal_temp_password"] = new_password
                except Exception:
                    pass
        elif action == "set_password" and portal_user:
            if not portal_globally_enabled or not portal_role_enabled:
                messages.error(request, "Portal is disabled in Settings.")
                return redirect(request.path)
            pw1 = str(request.POST.get("new_password") or "")
            pw2 = str(request.POST.get("confirm_password") or "")
            if len(pw1) < 8:
                messages.error(request, "Password must be at least 8 characters.")
                return redirect(request.path)
            if pw1 != pw2:
                messages.error(request, "Password confirmation does not match.")
                return redirect(request.path)
            portal_user.set_password(pw1)
            portal_user.must_change_password = True
            portal_user.save(update_fields=["password_hash", "must_change_password", "updated_at"])
            try:
                from portal.services import send_welcome_kit

                link = f"{portal_base_url()}/accounts/login/?role={portal_user.role}"
                send_welcome_kit(portal_user=portal_user, plain_password=pw1, login_link=link)
            except Exception:
                logger.exception("Failed to send welcome kit after manual password set")
            try:
                request.session["portal_temp_party_id"] = party.id
                request.session["portal_temp_password"] = pw1
            except Exception:
                pass
            messages.success(request, "Password updated and Welcome Kit sent (best-effort).")
        elif action == "update_permissions" and portal_user:
            selected = set(request.POST.getlist("perm") or [])
            for k in perm_keys:
                allowed = k in selected
                PortalPermission.objects.update_or_create(
                    portal_user=portal_user,
                    key=k,
                    defaults={"allowed": bool(allowed)},
                )
            messages.success(request, "Portal permissions updated.")
        elif action == "disable" and portal_user:
            portal_user.is_active = False
            portal_user.save(update_fields=["is_active"])
            messages.success(request, "Portal access disabled.")
        elif action == "enable" and portal_user:
            portal_user.is_active = True
            portal_user.save(update_fields=["is_active"])
            messages.success(request, "Portal access enabled.")
        elif action == "delete" and portal_user:
            portal_user.delete()
            portal_user = None
            messages.success(request, "Portal access deleted.")
        elif action == "update_username" and portal_user:
            new_username = (request.POST.get("username") or "").strip()
            if not new_username:
                messages.error(request, "Username cannot be empty.")
            elif PortalUser.objects.filter(username__iexact=new_username).exclude(id=portal_user.id).exists():
                messages.error(request, "Username is already taken.")
            else:
                portal_user.username = new_username[:80]
                portal_user.save(update_fields=["username"])
                messages.success(request, "Username updated.")

        return redirect(request.path)

    login_url = f"{portal_base_url()}/accounts/login/?role={effective_role}"
    after_login_urls: dict[str, str] = {}
    try:
        if effective_role == PortalUser.Role.CUSTOMER:
            after_login_urls = {
                "ecommerce": f"{portal_base_url()}{reverse('portal:customer_ecommerce_dashboard')}",
                "billing": f"{portal_base_url()}{reverse('portal:customer_billing_dashboard')}",
            }
        else:
            after_login_urls = {"dashboard": f"{portal_base_url()}{reverse('portal:supplier_dashboard')}"}
    except Exception:
        after_login_urls = {}
    return render(
        request,
        "portal/manage_party.html",
        {
            "party": party,
            "portal_user": portal_user,
            "login_url": login_url,
            "after_login_urls": after_login_urls,
            "new_password": new_password,
            "portal_globally_enabled": portal_globally_enabled,
            "portal_role_enabled": portal_role_enabled,
            "perm_keys": perm_keys,
            "perm_items": [{"key": k, "label": str(k).replace("_", " ").title()} for k in perm_keys],
            "perm_map": perm_map,
        },
    )


# -----------------------------------------------------------------------------
# STEP 50.1: CUSTOMER PORTAL CHAT, PROFILE, & SETTINGS VIEWS
# -----------------------------------------------------------------------------

@portal_login_required(role=PortalUser.Role.CUSTOMER)
def customer_portal_chat(request: HttpRequest) -> HttpResponse:
    """
    WhatsApp-like interactive communication screen for portal customer.
    Enforces 'view_chat' permission.
    """
    portal_user: PortalUser = request.portal_user  # type: ignore[attr-defined]
    portal_perms = getattr(request, "portal_perms", {})

    if portal_perms.get("view_chat", True) is False:
        messages.error(request, "Chat access has been disabled by company administrator.")
        return redirect("portal:customer_dashboard")

    from apps.platform.identity.models import Tenant, Company, TenantMembership
    from apps.platform.workforce.models import TeamChannel, TeamMessage
    from core_settings.communication_views import get_or_create_customer_support_channel

    owner = portal_user.owner
    # Find owner's active tenant and company
    membership = (
        TenantMembership.objects.select_related("tenant", "company")
        .filter(user=owner, is_active=True)
        .first()
    )
    tenant = getattr(membership, "tenant", None) or Tenant.objects.first()
    company = getattr(membership, "company", None) or Company.objects.first()

    channel = get_or_create_customer_support_channel(tenant, company, portal_user)

    chat_messages = TeamMessage.objects.filter(
        channel=channel,
        is_active=True,
    ).order_by("created_at")[:100]

    can_send = portal_perms.get("send_chat", True) is not False
    can_upload = portal_perms.get("upload_attachments", True) is not False

    context = {
        "portal_user": portal_user,
        "portal_perms": portal_perms,
        "party": portal_user.party,
        "channel": channel,
        "chat_messages": chat_messages,
        "can_send": can_send,
        "can_upload": can_upload,
        "company_name": company.name if company else (getattr(owner, "username", "") or "Company Support"),
    }
    return render(request, "portal/customer_chat.html", context)


@portal_login_required(role=PortalUser.Role.CUSTOMER)
@require_POST
def customer_portal_send_message(request: HttpRequest) -> HttpResponse:
    """
    Customer portal API to send message or video to company support channel.
    Enforces 'send_chat' and 'upload_attachments' permissions.
    """
    portal_user: PortalUser = request.portal_user  # type: ignore[attr-defined]
    portal_perms = getattr(request, "portal_perms", {})

    if portal_perms.get("send_chat", True) is False:
        return JsonResponse({"ok": False, "error": "Sending messages is disabled for your account."}, status=403)

    msg_text = request.POST.get("message", "").strip()
    msg_type = request.POST.get("message_type", "TEXT").upper()

    from apps.platform.identity.models import Tenant, Company, TenantMembership
    from apps.platform.workforce.models import TeamChannel, TeamMessage, EmployeeProfile
    from core_settings.communication_views import get_or_create_customer_support_channel, ALLOWED_VIDEO_MIMES, MAX_VIDEO_SIZE
    from django.core.files.storage import default_storage
    import uuid, mimetypes

    owner = portal_user.owner
    membership = (
        TenantMembership.objects.select_related("tenant", "company")
        .filter(user=owner, is_active=True)
        .first()
    )
    tenant = getattr(membership, "tenant", None) or Tenant.objects.first()
    company = getattr(membership, "company", None) or Company.objects.first()

    channel = get_or_create_customer_support_channel(tenant, company, portal_user)

    video_meta = {}
    if "video_file" in request.FILES:
        if portal_perms.get("upload_attachments", True) is False:
            return JsonResponse({"ok": False, "error": "Media uploads are disabled for your account."}, status=403)

        v_file = request.FILES["video_file"]
        if v_file.size > MAX_VIDEO_SIZE:
            return JsonResponse({"ok": False, "error": "File exceeds 50MB limit."}, status=400)

        content_type = v_file.content_type or mimetypes.guess_type(v_file.name)[0]
        if content_type not in ALLOWED_VIDEO_MIMES:
            return JsonResponse({"ok": False, "error": "Unsupported video format."}, status=400)

        file_path = default_storage.save(f"customer_media/{portal_user.id}/{uuid.uuid4().hex}_{v_file.name}", v_file)
        video_url = default_storage.url(file_path)
        msg_type = "VIDEO"
        video_meta = {
            "video_url": video_url,
            "filename": v_file.name,
            "size_bytes": v_file.size,
            "content_type": content_type,
        }

    if not msg_text and not video_meta:
        return JsonResponse({"ok": False, "error": "Message or video required."}, status=400)

    # Resolve EmployeeProfile proxy for customer
    cust_emp = EmployeeProfile.objects.filter(tenant=tenant, user=owner, metadata__is_customer_portal_proxy=True).first()
    if not cust_emp:
        cust_emp = EmployeeProfile.objects.create(
            tenant=tenant,
            company=company,
            user=owner,
            employee_code=f"CUST-{portal_user.id}",
            worker_type="EXTERNAL",
            lifecycle_status="ACTIVE",
            is_active=True,
            metadata={"is_customer_portal_proxy": True, "portal_user_id": portal_user.id},
        )

    # Attach customer author details in message metadata
    metadata = dict(video_meta)
    metadata.update({
        "sender_is_customer": True,
        "customer_id": portal_user.id,
        "customer_name": portal_user.party.name,
    })

    msg = TeamMessage.objects.create(
        tenant=tenant,
        channel=channel,
        sender=cust_emp,
        message=msg_text or "Video message",
        message_type=msg_type,
        metadata=metadata,
        is_active=True,
    )
    channel.updated_at = timezone.now()
    channel.save(update_fields=["updated_at"])

    # Create notification for company owner/staff
    try:
        from notifications.models import Notification
        Notification.objects.create(
            recipient=owner,
            title=f"New message from {portal_user.party.name}",
            message=(msg_text or "Video message")[:120],
            type="info",
            priority="normal",
            status="unread",
            action_url=f"/company/communication/?channel_id={channel.id}",
            dedupe_key=f"cust_msg_{msg.id}_{owner.id}",
        )
    except Exception as e:
        logger.warning(f"Could not dispatch notification: {e}")

    if request.headers.get("x-requested-with") == "XMLHttpRequest" or request.POST.get("is_ajax"):
        return JsonResponse({
            "ok": True,
            "message": {
                "id": str(msg.id),
                "text": msg.message,
                "message_type": msg.message_type,
                "created_at": msg.created_at.strftime("%I:%M %p"),
                "sender": portal_user.party.name,
                "video_url": metadata.get("video_url"),
            }
        })

    messages.success(request, "Message sent.")
    return redirect("portal:chat")


@portal_login_required(role=PortalUser.Role.CUSTOMER)
def portal_profile(request: HttpRequest) -> HttpResponse:
    """
    Customer portal profile overview & business contact details.
    """
    portal_user: PortalUser = request.portal_user  # type: ignore[attr-defined]
    portal_perms = getattr(request, "portal_perms", {})
    party = portal_user.party

    if request.method == "POST":
        email = (request.POST.get("email") or "").strip()
        address = (request.POST.get("address") or "").strip()
        if email:
            party.email = email
        if address:
            party.address = address
        party.save(update_fields=["email", "address"] if email and address else (["email"] if email else ["address"]))
        messages.success(request, "Profile updated successfully.")
        return redirect("portal:profile")

    return render(
        request,
        "portal/customer_profile.html",
        {
            "portal_user": portal_user,
            "portal_perms": portal_perms,
            "party": party,
        },
    )


@portal_login_required(role=PortalUser.Role.CUSTOMER)
def portal_settings(request: HttpRequest) -> HttpResponse:
    """
    Customer portal settings (notification preferences, theme, security).
    """
    portal_user: PortalUser = request.portal_user  # type: ignore[attr-defined]
    portal_perms = getattr(request, "portal_perms", {})
    party = portal_user.party

    pref_email = request.session.get("cust_pref_email", True)
    pref_sms = request.session.get("cust_pref_sms", True)

    if request.method == "POST":
        request.session["cust_pref_email"] = bool(request.POST.get("pref_email"))
        request.session["cust_pref_sms"] = bool(request.POST.get("pref_sms"))
        messages.success(request, "Preferences saved successfully.")
        return redirect("portal:settings")

    return render(
        request,
        "portal/customer_settings.html",
        {
            "portal_user": portal_user,
            "portal_perms": portal_perms,
            "party": party,
            "pref_email": pref_email,
            "pref_sms": pref_sms,
        },
    )

