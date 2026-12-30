import os

path = r"C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem\reports\views.py"
with open(path, "r", encoding="utf-8") as f:
    text = f.read()

# 1. Update imports
old_imp = "from commerce.models import Product, StockEntry, Quotation"
new_imp = "from commerce.models import Product, StockEntry, Quotation, Category, Warehouse"
assert old_imp in text, "old_imp not found"
text = text.replace(old_imp, new_imp, 1)

# 2. Replacement for stock_summary
old_stock_summary = """def stock_summary(request):
    q = (request.GET.get("q") or "").strip()
    products = Product.objects.filter(owner=request.user).annotate(
        total_in=Sum(
            Case(
                When(stockentry__entry_type='IN', then=F('stockentry__quantity')),
                default=Value(0),
                output_field=DecimalField(max_digits=10, decimal_places=2)
            )
        ),
        total_out=Sum(
            Case(
                When(stockentry__entry_type='OUT', then=F('stockentry__quantity')),
                default=Value(0),
                output_field=DecimalField(max_digits=10, decimal_places=2)
            )
        ),
        net_stock=F('total_in') - F('total_out')
    )
    if q:
        products = products.filter(name__icontains=q)

    return render(request, 'reports/stock_summary.html', {
        'products': products,
        "q": q,
    })"""

new_stock_summary = """def stock_summary(request):
    q = (request.GET.get("q") or "").strip()
    category_id = (request.GET.get("category") or "").strip()

    products = Product.objects.filter(owner=request.user).select_related("category").annotate(
        total_in=Sum(
            Case(
                When(stockentry__entry_type='IN', then=F('stockentry__quantity')),
                default=Value(0),
                output_field=DecimalField(max_digits=10, decimal_places=2)
            )
        ),
        total_out=Sum(
            Case(
                When(stockentry__entry_type='OUT', then=F('stockentry__quantity')),
                default=Value(0),
                output_field=DecimalField(max_digits=10, decimal_places=2)
            )
        ),
        net_stock=F('total_in') - F('total_out')
    ).order_by("name")

    if category_id and category_id.isdigit():
        products = products.filter(category_id=int(category_id))
    if q:
        products = products.filter(
            Q(name__icontains=q)
            | Q(sku__icontains=q)
        )

    categories = Category.objects.filter(owner=request.user).order_by("name")
    
    # Calculate valuation and total stock units
    total_items = 0
    total_valuation = Decimal("0.00")
    for p in products:
        qty = Decimal(str(p.net_stock if p.net_stock is not None else p.stock))
        total_items += qty
        total_valuation += (qty * Decimal(str(p.price or "0.00")))

    return render(request, 'reports/stock_summary.html', {
        'products': products,
        'categories': categories,
        'selected_category': category_id,
        'total_items': total_items,
        'total_valuation': total_valuation,
        "q": q,
    })"""

assert old_stock_summary in text, "old_stock_summary not found"
text = text.replace(old_stock_summary, new_stock_summary, 1)

# 3. Replacement for low_stock
old_low_stock = """def low_stock(request):
    products = list(Product.objects.filter(owner=request.user, stock__lte=F("min_stock")).order_by("name"))

    popup_product = None
    popup_best = None
    try:
        from procurement.services import best_supplier_map_for_products

        best_map = best_supplier_map_for_products(request.user, [int(p.id) for p in products])
        for p in products:
            best = best_map.get(int(p.id))
            setattr(p, "best_supplier", best)
            if not popup_product and best is not None:
                popup_product = p
                popup_best = best
    except Exception:
        for p in products:
            setattr(p, "best_supplier", None)

    return render(request, 'reports/low_stock.html', {
        'products': products,
        'popup_product': popup_product,
        'popup_best': popup_best,
    })"""

new_low_stock = """def low_stock(request):
    q = (request.GET.get("q") or "").strip()
    category_id = (request.GET.get("category") or "").strip()

    qs = Product.objects.filter(owner=request.user, stock__lte=F("min_stock")).select_related("category").order_by("name")
    if category_id and category_id.isdigit():
        qs = qs.filter(category_id=int(category_id))
    if q:
        qs = qs.filter(
            Q(name__icontains=q)
            | Q(sku__icontains=q)
        )

    products = list(qs)
    categories = Category.objects.filter(owner=request.user).order_by("name")

    popup_product = None
    popup_best = None
    try:
        from procurement.services import best_supplier_map_for_products

        best_map = best_supplier_map_for_products(request.user, [int(p.id) for p in products])
        for p in products:
            best = best_map.get(int(p.id))
            setattr(p, "best_supplier", best)
            if not popup_product and best is not None:
                popup_product = p
                popup_best = best
    except Exception:
        for p in products:
            setattr(p, "best_supplier", None)

    return render(request, 'reports/low_stock.html', {
        'products': products,
        'categories': categories,
        'selected_category': category_id,
        'search_query': q,
        'popup_product': popup_product,
        'popup_best': popup_best,
    })"""

assert old_low_stock in text, "old_low_stock not found"
text = text.replace(old_low_stock, new_low_stock, 1)

# 4. Replacement for inventory_summary and inventory_books
old_inv_block = """def inventory_summary(request):
    denied = _require_feature(request, "reports.inventory_summary", "Inventory Summary")
    if denied:
        return denied

    as_of = parse_date((request.GET.get("as_of") or "").strip()) or now().date()
    try:
        data = gl_reports.warehouse_stock(owner=request.user, as_of=as_of)
    except OperationalError:
        messages.warning(request, "Stock ledger tables not ready. Run migrations to enable this report.")
        data = {"rows": []}
    return render(request, "reports/modules/inventory_summary.html", {"as_of": as_of, "rows": data.get("rows", [])})


@login_required
def inventory_books(request):
    denied = _require_feature(request, "reports.inventory_books", "Inventory Books")
    if denied:
        return denied

    product_id_raw = (request.GET.get("product_id") or "").strip()
    warehouse_id_raw = (request.GET.get("warehouse_id") or "").strip()
    date_from = parse_date(request.GET.get("from") or "")
    date_to = parse_date(request.GET.get("to") or "")

    product_id = int(product_id_raw) if product_id_raw.isdigit() else None
    warehouse_id = int(warehouse_id_raw) if warehouse_id_raw.isdigit() else None

    products = Product.objects.filter(owner=request.user).order_by("name").only("id", "name")
    movement = None
    if product_id:
        try:
            movement = gl_reports.product_movement(
                owner=request.user,
                product_id=product_id,
                warehouse_id=warehouse_id,
                date_from=date_from,
                date_to=date_to,
            )
        except OperationalError:
            messages.warning(request, "Stock ledger tables not ready. Run migrations to enable this report.")
            movement = {"rows": []}

    return render(
        request,
        "reports/modules/inventory_books.html",
        {
            "products": products,
            "selected_product_id": product_id,
            "selected_warehouse_id": warehouse_id,
            "date_from": date_from,
            "date_to": date_to,
            "rows": (movement or {}).get("rows", []) if movement else [],
        },
    )"""

new_inv_block = """def inventory_summary(request):
    denied = _require_feature(request, "reports.inventory_summary", "Inventory Summary")
    if denied:
        return denied

    as_of = parse_date((request.GET.get("as_of") or "").strip()) or now().date()
    warehouse_id_raw = (request.GET.get("warehouse_id") or "").strip()
    warehouse_id = int(warehouse_id_raw) if warehouse_id_raw.isdigit() else None

    try:
        data = gl_reports.warehouse_stock(owner=request.user, as_of=as_of)
        rows = data.get("rows", [])
        if warehouse_id:
            rows = [r for r in rows if r.get("warehouse_id") == warehouse_id]
    except OperationalError:
        messages.warning(request, "Stock ledger tables not ready. Run migrations to enable this report.")
        rows = []

    warehouses = Warehouse.objects.all().order_by("name")
    total_qty_in = sum(Decimal(str(r.get("qty_in", 0))) for r in rows)
    total_qty_out = sum(Decimal(str(r.get("qty_out", 0))) for r in rows)
    total_closing = sum(Decimal(str(r.get("closing_qty", 0))) for r in rows)

    return render(
        request,
        "reports/modules/inventory_summary.html",
        {
            "as_of": as_of,
            "warehouses": warehouses,
            "selected_warehouse_id": warehouse_id,
            "rows": rows,
            "total_qty_in": total_qty_in,
            "total_qty_out": total_qty_out,
            "total_closing": total_closing,
        },
    )


@login_required
def inventory_books(request):
    denied = _require_feature(request, "reports.inventory_books", "Inventory Books")
    if denied:
        return denied

    product_id_raw = (request.GET.get("product_id") or "").strip()
    warehouse_id_raw = (request.GET.get("warehouse_id") or "").strip()
    date_from = parse_date(request.GET.get("from") or "")
    date_to = parse_date(request.GET.get("to") or "")

    product_id = int(product_id_raw) if product_id_raw.isdigit() else None
    warehouse_id = int(warehouse_id_raw) if warehouse_id_raw.isdigit() else None

    products = Product.objects.filter(owner=request.user).order_by("name").only("id", "name")
    warehouses = Warehouse.objects.all().order_by("name")
    movement = None
    if product_id:
        try:
            movement = gl_reports.product_movement(
                owner=request.user,
                product_id=product_id,
                warehouse_id=warehouse_id,
                date_from=date_from,
                date_to=date_to,
            )
        except OperationalError:
            messages.warning(request, "Stock ledger tables not ready. Run migrations to enable this report.")
            movement = {"rows": []}

    rows = (movement or {}).get("rows", []) if movement else []
    total_in = sum(Decimal(str(r.get("qty_in", 0))) for r in rows)
    total_out = sum(Decimal(str(r.get("qty_out", 0))) for r in rows)

    return render(
        request,
        "reports/modules/inventory_books.html",
        {
            "products": products,
            "warehouses": warehouses,
            "selected_product_id": product_id,
            "selected_warehouse_id": warehouse_id,
            "date_from": date_from,
            "date_to": date_to,
            "rows": rows,
            "total_in": total_in,
            "total_out": total_out,
        },
    )"""

assert old_inv_block in text, "old_inv_block not found"
text = text.replace(old_inv_block, new_inv_block, 1)

with open(path, "w", encoding="utf-8") as f:
    f.write(text)
print("Updated reports/views.py for Step 19 successfully!")

