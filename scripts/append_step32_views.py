import pathlib

p = pathlib.Path(r"C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem\commerce\views.py")
content = p.read_text(encoding="utf-8")

views_code = '''

# ==============================================================================
# INVENTORY MASTERS: MATERIAL CENTRE GROUPS, UNITS & UNIT CONVERSIONS (STEP 32)
# ==============================================================================

@login_required
def warehouse_group_list(request):
    """
    Material Centre Group Master List View.
    Groups existing warehouses by region/location to represent Material Centre Groups.
    """
    q = (request.GET.get("q") or "").strip()
    qs = Warehouse.objects.all()
    if q:
        qs = qs.filter(Q(name__icontains=q) | Q(location__icontains=q))

    # Aggregate by location/group
    groups_data = qs.values("location").annotate(
        center_count=Count("id"),
        total_capacity=Sum("capacity")
    ).order_by("location")

    grouped_list = []
    for g in groups_data:
        loc = g["location"] or "Unassigned Zone"
        centers = list(qs.filter(location=g["location"]))
        grouped_list.append({
            "group_name": loc,
            "center_count": g["center_count"],
            "total_capacity": g["total_capacity"] or 0,
            "centers": centers,
        })

    paginator = Paginator(grouped_list, 15)
    page_obj = paginator.get_page(request.GET.get("page") or 1)

    return render(request, "commerce/warehouse_group_list.html", {
        "groups": page_obj.object_list,
        "page_obj": page_obj,
        "q": q,
        "erp_can_edit": erp_can_edit(request.user),
        "erp_can_delete": erp_can_delete(request.user),
    })


@login_required
def unit_list(request):
    """
    Unit Master List View.
    Lists canonical units defined across products and active conversions.
    """
    q = (request.GET.get("q") or "").strip()
    products_qs = Product.objects.filter(owner=request.user) if not (request.user.is_staff or request.user.is_superuser) else Product.objects.all()
    if q:
        products_qs = products_qs.filter(Q(unit__icontains=q) | Q(name__icontains=q))

    units_data = products_qs.exclude(unit__isnull=True).exclude(unit="").values("unit").annotate(
        item_count=Count("id"),
        total_stock=Sum("stock")
    ).order_by("unit")

    unit_records = []
    for idx, u in enumerate(units_data, 1):
        u_name = u["unit"]
        unit_records.append({
            "id": idx,
            "name": u_name,
            "type": "Base Unit",
            "item_count": u["item_count"],
            "total_stock": u["total_stock"] or 0,
        })

    paginator = Paginator(unit_records, 15)
    page_obj = paginator.get_page(request.GET.get("page") or 1)

    return render(request, "commerce/unit_list.html", {
        "units": page_obj.object_list,
        "page_obj": page_obj,
        "q": q,
        "erp_can_edit": erp_can_edit(request.user),
        "erp_can_delete": erp_can_delete(request.user),
    })


@login_required
def unit_conversion_list(request):
    """
    Unit Conversion Master List View.
    Lists multi-UOM conversions linking secondary units to base product units.
    """
    from procurement.models import ProductUnit
    q = (request.GET.get("q") or "").strip()
    qs = ProductUnit.objects.select_related("product").filter(owner=request.user) if not (request.user.is_staff or request.user.is_superuser) else ProductUnit.objects.select_related("product").all()
    if q:
        qs = qs.filter(Q(unit_name__icontains=q) | Q(product__name__icontains=q) | Q(product__unit__icontains=q))

    qs = qs.order_by("-updated_at", "-id")
    paginator = Paginator(qs, 15)
    page_obj = paginator.get_page(request.GET.get("page") or 1)

    return render(request, "commerce/unit_conversion_list.html", {
        "conversions": page_obj.object_list,
        "page_obj": page_obj,
        "q": q,
        "erp_can_edit": erp_can_edit(request.user),
        "erp_can_delete": erp_can_delete(request.user),
    })


@login_required
def unit_conversion_create(request):
    """Create a new Product Unit Conversion."""
    from procurement.models import ProductUnit
    from .forms import ProductUnitConversionForm

    if not erp_can_edit(request.user):
        messages.error(request, "Permission denied: view-only role cannot create unit conversions.")
        return redirect("commerce:unit_conversion_list")

    if request.method == "POST":
        form = ProductUnitConversionForm(request.POST)
        if form.is_valid():
            conv = form.save(commit=False)
            conv.owner = request.user
            conv.save()
            messages.success(request, f"Unit conversion '{conv.unit_name}' for {conv.product.name} created successfully.")
            return redirect("commerce:unit_conversion_list")
    else:
        form = ProductUnitConversionForm()
        if not (request.user.is_staff or request.user.is_superuser):
            form.fields["product"].queryset = Product.objects.filter(owner=request.user)

    return render(request, "commerce/unit_conversion_form.html", {
        "form": form,
        "title": "Create Unit Conversion",
        "subtitle": "Define multiplier relative to product base UOM",
        "is_edit": False,
    })


@login_required
def unit_conversion_edit(request, pk: int):
    """Edit an existing Product Unit Conversion."""
    from procurement.models import ProductUnit
    from .forms import ProductUnitConversionForm

    if not erp_can_edit(request.user):
        messages.error(request, "Permission denied: view-only role cannot edit unit conversions.")
        return redirect("commerce:unit_conversion_list")

    conv = get_object_or_404(ProductUnit, pk=pk)
    if not (request.user.is_staff or request.user.is_superuser) and conv.owner_id != request.user.id:
        messages.error(request, "Permission denied: unauthorized unit conversion.")
        return redirect("commerce:unit_conversion_list")

    if request.method == "POST":
        form = ProductUnitConversionForm(request.POST, instance=conv)
        if form.is_valid():
            form.save()
            messages.success(request, f"Unit conversion '{conv.unit_name}' updated successfully.")
            return redirect("commerce:unit_conversion_list")
    else:
        form = ProductUnitConversionForm(instance=conv)
        if not (request.user.is_staff or request.user.is_superuser):
            form.fields["product"].queryset = Product.objects.filter(owner=request.user)

    return render(request, "commerce/unit_conversion_form.html", {
        "form": form,
        "conversion": conv,
        "title": f"Edit Unit Conversion: {conv.unit_name}",
        "subtitle": f"Product: {conv.product.name} (Base: {conv.product.unit})",
        "is_edit": True,
    })


@login_required
def unit_conversion_delete(request, pk: int):
    """Delete an existing Product Unit Conversion."""
    from procurement.models import ProductUnit

    if not erp_can_delete(request.user):
        messages.error(request, "Permission denied: only Admin can delete unit conversions.")
        return redirect("commerce:unit_conversion_list")

    conv = get_object_or_404(ProductUnit, pk=pk)
    if not (request.user.is_staff or request.user.is_superuser) and conv.owner_id != request.user.id:
        messages.error(request, "Permission denied: unauthorized unit conversion.")
        return redirect("commerce:unit_conversion_list")

    if request.method == "POST":
        conv_name = conv.unit_name
        conv.delete()
        messages.success(request, f"Unit conversion '{conv_name}' deleted successfully.")
        return redirect("commerce:unit_conversion_list")

    return render(request, "commerce/unit_conversion_confirm_delete.html", {"conversion": conv})
'''

p.write_text(content + views_code, encoding="utf-8")
print("Appended Step 32 inventory master views to commerce/views.py")

