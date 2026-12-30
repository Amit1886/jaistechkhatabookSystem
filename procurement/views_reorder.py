from __future__ import annotations

import json
from decimal import Decimal

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db import transaction
from django.http import HttpRequest, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods, require_POST

from commerce.models import Category, Party, Product, Warehouse
from procurement.models import StockReorderRule, SupplierProduct
from procurement.stock_reorder_service import StockReorderService


def _get_tenant(request: HttpRequest):
    return request.user


@login_required
def reorder_dashboard(request: HttpRequest) -> HttpResponse:
    """
    Smart Reorder Dashboard displaying aggregate KPIs, status distribution,
    warehouse filter, and real-time replenishment recommendations.
    """
    tenant = _get_tenant(request)
    warehouse_id = request.GET.get("warehouse")
    status_filter = request.GET.get("status")
    search_query = request.GET.get("q", "").strip()

    warehouse = None
    if warehouse_id:
        warehouse = Warehouse.objects.filter(id=warehouse_id).first()

    summary = StockReorderService.get_dashboard_summary(tenant, warehouse=warehouse)
    items = summary["items"]

    if status_filter:
        items = [i for i in items if i["status"] == status_filter]
    if search_query:
        sq = search_query.lower()
        items = [i for i in items if sq in i["product_name"].lower() or sq in i["product_sku"].lower()]

    # Sort items: CRITICAL, OUT_OF_STOCK, REORDER_DUE, WATCH first
    severity_rank = {
        StockReorderService.STATUS_CRITICAL: 1,
        StockReorderService.STATUS_OUT_OF_STOCK: 2,
        StockReorderService.STATUS_REORDER_DUE: 3,
        StockReorderService.STATUS_SUPPLIER_UNAVAILABLE: 4,
        StockReorderService.STATUS_WATCH: 5,
        StockReorderService.STATUS_OVERSTOCK: 6,
        StockReorderService.STATUS_INSUFFICIENT_HISTORY: 7,
        StockReorderService.STATUS_NORMAL: 8,
        StockReorderService.STATUS_RULE_NOT_CONFIGURED: 9,
    }
    items.sort(key=lambda x: (severity_rank.get(x["status"], 99), -float(x["suggested_reorder_qty"])))

    warehouses = Warehouse.objects.all()

    context = {
        "summary": summary,
        "items": items,
        "warehouses": warehouses,
        "selected_warehouse": warehouse,
        "selected_status": status_filter,
        "search_query": search_query,
    }
    return render(request, "procurement/reorder_dashboard.html", context)


@login_required
def reorder_rules_list(request: HttpRequest) -> HttpResponse:
    """
    List and filter configured stock reorder rules with rule priority and status.
    """
    tenant = _get_tenant(request)
    rules_qs = StockReorderRule.objects.filter(owner=tenant).select_related(
        "product", "warehouse", "category", "preferred_supplier"
    ).order_by("-priority", "-id")

    # Search & filters
    q = request.GET.get("q", "").strip()
    if q:
        rules_qs = rules_qs.filter(
            product__name__icontains=q
        ) | rules_qs.filter(category__name__icontains=q)

    wh_id = request.GET.get("warehouse")
    if wh_id:
        rules_qs = rules_qs.filter(warehouse_id=wh_id)

    status = request.GET.get("is_active")
    if status in ["true", "1"]:
        rules_qs = rules_qs.filter(is_active=True)
    elif status in ["false", "0"]:
        rules_qs = rules_qs.filter(is_active=False)

    warehouses = Warehouse.objects.all()

    context = {
        "rules": rules_qs,
        "warehouses": warehouses,
        "q": q,
        "selected_warehouse_id": wh_id,
        "selected_status": status,
    }
    return render(request, "procurement/reorder_rules_list.html", context)


@login_required
def reorder_rule_create(request: HttpRequest) -> HttpResponse:
    """
    Create a new Reorder Rule at Product, Warehouse, Category, or Global level.
    """
    tenant = _get_tenant(request)

    if request.method == "POST":
        product_id = request.POST.get("product")
        category_id = request.POST.get("category")
        warehouse_id = request.POST.get("warehouse")
        min_stock = Decimal(request.POST.get("min_stock") or "0.00")
        max_stock = Decimal(request.POST.get("max_stock") or "100.00")
        safety_stock = Decimal(request.POST.get("safety_stock") or "10.00")
        reorder_point_val = request.POST.get("reorder_point")
        reorder_point = Decimal(reorder_point_val) if reorder_point_val else None

        preferred_supplier_id = request.POST.get("preferred_supplier")
        lead_time = int(request.POST.get("supplier_lead_time_days") or 7)
        moq = Decimal(request.POST.get("moq") or "1.00")
        multiple = Decimal(request.POST.get("reorder_multiple") or "1.00")
        demand_period_days = int(request.POST.get("demand_period_days") or 30)
        review_frequency = request.POST.get("review_frequency") or "WEEKLY"
        priority = int(request.POST.get("priority") or 10)
        is_active = request.POST.get("is_active") == "on"

        product = Product.objects.filter(owner=tenant, id=product_id).first() if product_id else None
        category = Category.objects.filter(id=category_id).first() if category_id else None
        warehouse = Warehouse.objects.filter(id=warehouse_id).first() if warehouse_id else None
        supplier = Party.objects.filter(owner=tenant, id=preferred_supplier_id).first() if preferred_supplier_id else None

        with transaction.atomic():
            rule = StockReorderRule.objects.create(
                owner=tenant,
                product=product,
                category=category,
                warehouse=warehouse,
                min_stock=min_stock,
                max_stock=max_stock,
                safety_stock=safety_stock,
                reorder_point=reorder_point,
                preferred_supplier=supplier,
                supplier_lead_time_days=lead_time,
                moq=moq,
                reorder_multiple=multiple,
                demand_period_days=demand_period_days,
                review_frequency=review_frequency,
                priority=priority,
                is_active=is_active,
                created_by=request.user,
                updated_by=request.user,
            )

            # Handle alternative suppliers
            alt_ids = request.POST.getlist("alternative_suppliers")
            if alt_ids:
                alts = Party.objects.filter(owner=tenant, id__in=alt_ids)
                rule.alternative_suppliers.set(alts)

        messages.success(request, f"Reorder rule #{rule.id} created successfully.")
        return redirect("procurement:reorder_rules_list")

    products = Product.objects.filter(owner=tenant).order_by("name")
    categories = Category.objects.all().order_by("name")
    warehouses = Warehouse.objects.all().order_by("name")
    suppliers = Party.objects.filter(owner=tenant, party_type__iexact="supplier").order_by("name")

    context = {
        "products": products,
        "categories": categories,
        "warehouses": warehouses,
        "suppliers": suppliers,
    }
    return render(request, "procurement/reorder_rule_form.html", context)


@login_required
def reorder_rule_edit(request: HttpRequest, rule_id: int) -> HttpResponse:
    """
    Edit an existing Reorder Rule.
    """
    tenant = _get_tenant(request)
    rule = get_object_or_404(StockReorderRule, owner=tenant, id=rule_id)

    if request.method == "POST":
        product_id = request.POST.get("product")
        category_id = request.POST.get("category")
        warehouse_id = request.POST.get("warehouse")
        rule.min_stock = Decimal(request.POST.get("min_stock") or "0.00")
        rule.max_stock = Decimal(request.POST.get("max_stock") or "100.00")
        rule.safety_stock = Decimal(request.POST.get("safety_stock") or "10.00")
        reorder_point_val = request.POST.get("reorder_point")
        rule.reorder_point = Decimal(reorder_point_val) if reorder_point_val else None

        preferred_supplier_id = request.POST.get("preferred_supplier")
        rule.supplier_lead_time_days = int(request.POST.get("supplier_lead_time_days") or 7)
        rule.moq = Decimal(request.POST.get("moq") or "1.00")
        rule.reorder_multiple = Decimal(request.POST.get("reorder_multiple") or "1.00")
        rule.demand_period_days = int(request.POST.get("demand_period_days") or 30)
        rule.review_frequency = request.POST.get("review_frequency") or "WEEKLY"
        rule.priority = int(request.POST.get("priority") or 10)
        rule.is_active = request.POST.get("is_active") == "on"
        rule.updated_by = request.user

        rule.product = Product.objects.filter(owner=tenant, id=product_id).first() if product_id else None
        rule.category = Category.objects.filter(id=category_id).first() if category_id else None
        rule.warehouse = Warehouse.objects.filter(id=warehouse_id).first() if warehouse_id else None
        rule.preferred_supplier = Party.objects.filter(owner=tenant, id=preferred_supplier_id).first() if preferred_supplier_id else None

        with transaction.atomic():
            rule.save()
            alt_ids = request.POST.getlist("alternative_suppliers")
            if alt_ids:
                alts = Party.objects.filter(owner=tenant, id__in=alt_ids)
                rule.alternative_suppliers.set(alts)
            else:
                rule.alternative_suppliers.clear()

        messages.success(request, f"Reorder rule #{rule.id} updated successfully.")
        return redirect("procurement:reorder_rules_list")

    products = Product.objects.filter(owner=tenant).order_by("name")
    categories = Category.objects.all().order_by("name")
    warehouses = Warehouse.objects.all().order_by("name")
    suppliers = Party.objects.filter(owner=tenant, party_type__iexact="supplier").order_by("name")

    context = {
        "rule": rule,
        "products": products,
        "categories": categories,
        "warehouses": warehouses,
        "suppliers": suppliers,
        "is_edit": True,
    }
    return render(request, "procurement/reorder_rule_form.html", context)


@login_required
@require_POST
def reorder_rule_toggle(request: HttpRequest, rule_id: int) -> HttpResponse:
    """
    Toggle rule activation status.
    """
    tenant = _get_tenant(request)
    rule = get_object_or_404(StockReorderRule, owner=tenant, id=rule_id)
    rule.is_active = not rule.is_active
    rule.updated_by = request.user
    rule.save(update_fields=["is_active", "updated_by", "updated_at"])
    messages.success(request, f"Rule #{rule.id} status changed to {'Active' if rule.is_active else 'Inactive'}.")
    return redirect("procurement:reorder_rules_list")


@login_required
def reorder_calculation_detail(request: HttpRequest, product_id: int) -> HttpResponse:
    """
    In-depth calculation trace and explanation view for a specific product and optional warehouse.
    """
    tenant = _get_tenant(request)
    product = get_object_or_404(Product, owner=tenant, id=product_id)
    warehouse_id = request.GET.get("warehouse")
    warehouse = Warehouse.objects.filter(id=warehouse_id).first() if warehouse_id else None

    calc = StockReorderService.evaluate_reorder(tenant, product, warehouse=warehouse)
    rule = StockReorderRule.objects.filter(owner=tenant, id=calc["rule_id"]).first() if calc["rule_id"] else None
    warehouses = Warehouse.objects.all()

    context = {
        "product": product,
        "warehouse": warehouse,
        "warehouses": warehouses,
        "calc": calc,
        "rule": rule,
    }
    return render(request, "procurement/reorder_calculation_detail.html", context)


@login_required
def reorder_exception_dashboard(request: HttpRequest) -> HttpResponse:
    """
    Dashboard dedicated to items requiring human review:
    - Out of stock
    - Supplier unavailable
    - Overstock
    - Insufficient history
    - Rule not configured
    """
    tenant = _get_tenant(request)
    summary = StockReorderService.get_dashboard_summary(tenant)
    all_items = summary["items"]

    exception_statuses = [
        StockReorderService.STATUS_OUT_OF_STOCK,
        StockReorderService.STATUS_CRITICAL,
        StockReorderService.STATUS_SUPPLIER_UNAVAILABLE,
        StockReorderService.STATUS_OVERSTOCK,
        StockReorderService.STATUS_INSUFFICIENT_HISTORY,
        StockReorderService.STATUS_RULE_NOT_CONFIGURED,
    ]
    exceptions = [i for i in all_items if i["status"] in exception_statuses]

    context = {
        "exceptions": exceptions,
        "total_exceptions": len(exceptions),
    }
    return render(request, "procurement/reorder_exception_dashboard.html", context)


@login_required
def api_reorder_preview(request: HttpRequest) -> JsonResponse:
    """
    API endpoint for real-time preview of reorder calculation given product and warehouse.
    """
    tenant = _get_tenant(request)
    product_id = request.GET.get("product_id")
    warehouse_id = request.GET.get("warehouse_id")

    if not product_id:
        return JsonResponse({"error": "product_id is required"}, status=400)

    product = Product.objects.filter(owner=tenant, id=product_id).first()
    if not product:
        return JsonResponse({"error": "Product not found"}, status=404)

    warehouse = Warehouse.objects.filter(id=warehouse_id).first() if warehouse_id else None
    result = StockReorderService.evaluate_reorder(tenant, product, warehouse=warehouse)

    # Convert Decimals to float/str for json serialization
    def serialize_val(v):
        if isinstance(v, Decimal):
            return str(v)
        return v

    serialized = {k: serialize_val(v) for k, v in result.items()}
    return JsonResponse({"success": True, "data": serialized})
