from __future__ import annotations

from decimal import Decimal
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.http import Http404, JsonResponse, HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, render
from django.views.decorators.http import require_GET, require_POST

from commerce.models import Product, Warehouse
from procurement.models import ReplenishmentProposal, SupplierComparisonSnapshot
from procurement.supplier_rate_comparison_service import SupplierRateComparisonService


@login_required
@require_GET
def rate_comparison_workspace(request: HttpRequest) -> HttpResponse:
    """
    Main Multi-Supplier Rate Comparison Workspace view.
    Accepts product_id, requested quantity, warehouse_id, and proposal_id.
    """
    owner = request.user
    product_id = request.GET.get("product_id")
    proposal_id = request.GET.get("proposal_id")
    qty_param = request.GET.get("qty", "10")
    warehouse_id = request.GET.get("warehouse_id")

    try:
        qty = Decimal(str(qty_param))
    except Exception:
        qty = Decimal("10.000")

    proposal = None
    if proposal_id:
        proposal = ReplenishmentProposal.objects.filter(id=proposal_id, owner=owner).first()
        if proposal and not product_id:
            product_id = proposal.product_id
            qty = proposal.suggested_quantity
            if proposal.warehouse and not warehouse_id:
                warehouse_id = proposal.warehouse_id

    warehouse = None
    if warehouse_id:
        warehouse = Warehouse.objects.filter(id=warehouse_id).first()

    product = None
    if product_id:
        product = Product.objects.filter(id=product_id, owner=owner).first()
        if not product:
            raise Http404("Product not found or access denied.")

    comparison_result = None
    if product:
        comparison_result = SupplierRateComparisonService.compare_rates_for_product(
            owner=owner,
            product=product,
            requested_quantity=qty,
            warehouse=warehouse,
            replenishment_proposal=proposal,
            user=request.user,
            save_snapshot=True,
        )

    products_list = Product.objects.filter(owner=owner).order_by("name")[:100]
    warehouses_list = Warehouse.objects.all().order_by("name")

    # Recent comparison history for this product or tenant
    recent_snapshots = (
        SupplierComparisonSnapshot.objects.filter(owner=owner)
        .select_related("product", "best_price_supplier", "recommended_supplier")
        .order_by("-created_at")[:10]
    )

    return render(
        request,
        "procurement/rate_comparison_workspace.html",
        {
            "product": product,
            "proposal": proposal,
            "warehouse": warehouse,
            "requested_quantity": qty,
            "comparison": comparison_result,
            "products_list": products_list,
            "warehouses_list": warehouses_list,
            "recent_snapshots": recent_snapshots,
        },
    )


@login_required
@require_GET
def rate_comparison_for_product(request: HttpRequest, product_id: int) -> HttpResponse:
    """
    Direct endpoint for comparing rates for a specific product.
    """
    product = get_object_or_404(Product, id=product_id, owner=request.user)
    qty_param = request.GET.get("qty", "10")
    try:
        qty = Decimal(str(qty_param))
    except Exception:
        qty = Decimal("10.000")

    comparison_result = SupplierRateComparisonService.compare_rates_for_product(
        owner=request.user,
        product=product,
        requested_quantity=qty,
        user=request.user,
        save_snapshot=True,
    )

    return render(
        request,
        "procurement/rate_comparison_workspace.html",
        {
            "product": product,
            "requested_quantity": qty,
            "comparison": comparison_result,
            "products_list": Product.objects.filter(owner=request.user).order_by("name")[:100],
            "warehouses_list": Warehouse.objects.all().order_by("name"),
            "recent_snapshots": SupplierComparisonSnapshot.objects.filter(owner=request.user).order_by("-created_at")[:10],
        },
    )


@login_required
@require_GET
def api_compare_rates(request: HttpRequest) -> JsonResponse:
    """
    REST API endpoint for dynamic multi-supplier comparison without page reload.
    """
    product_id = request.GET.get("product_id")
    if not product_id:
        return JsonResponse({"success": False, "error": "product_id is required"}, status=400)

    product = Product.objects.filter(id=product_id, owner=request.user).first()
    if not product:
        return JsonResponse({"success": False, "error": "Product not found or access denied."}, status=404)

    qty_param = request.GET.get("qty", "10")
    try:
        qty = Decimal(str(qty_param))
    except Exception:
        qty = Decimal("10.000")

    proposal_id = request.GET.get("proposal_id")
    proposal = None
    if proposal_id:
        proposal = ReplenishmentProposal.objects.filter(id=proposal_id, owner=request.user).first()

    warehouse_id = request.GET.get("warehouse_id")
    warehouse = None
    if warehouse_id:
        warehouse = Warehouse.objects.filter(id=warehouse_id).first()

    result = SupplierRateComparisonService.compare_rates_for_product(
        owner=request.user,
        product=product,
        requested_quantity=qty,
        warehouse=warehouse,
        replenishment_proposal=proposal,
        user=request.user,
        save_snapshot=True,
    )

    # Convert Decimals to string/float for JSON response
    return JsonResponse({"success": True, "data": result})


@login_required
@require_GET
def snapshot_detail(request: HttpRequest, snapshot_code: str) -> HttpResponse:
    """
    View historic immutable comparison snapshot.
    """
    snapshot = get_object_or_404(
        SupplierComparisonSnapshot,
        snapshot_code=snapshot_code,
        owner=request.user,
    )

    return render(
        request,
        "procurement/comparison_snapshot_detail.html",
        {
            "snapshot": snapshot,
            "product": snapshot.product,
            "comparison_data": snapshot.comparison_data,
        },
    )
