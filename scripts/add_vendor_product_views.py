import os

path = r"C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem\storefront\store_views.py"
with open(path, "r", encoding="utf-8") as f:
    text = f.read()

# 1. Update import
old_import = "from .forms import CheckoutForm, VendorProductListingForm"
new_import = "from .forms import CheckoutForm, VendorProductListingForm, VendorProductCreateForm"

assert old_import in text, "old_import not found"
text = text.replace(old_import, new_import, 1)

# 2. Add vendor_product_create, vendor_product_detail, vendor_product_delete
new_views = '''
@login_required
def vendor_product_create(request, subdomain: str):
    vendor = _resolve_vendor_from_path(subdomain)
    ensure_vendor_access(request=request, vendor=vendor)

    if request.method == "POST":
        form = VendorProductCreateForm(request.POST)
        if form.is_valid():
            cd = form.cleaned_data
            sku = cd["sku"].strip()
            name = cd["name"].strip()
            price = cd["price"]
            mrp = cd.get("mrp") or price
            stock = cd.get("stock") or 0
            category = cd.get("category")
            description = cd.get("description", "").strip()
            is_online = cd.get("is_online", True)
            is_featured = cd.get("is_featured", False)

            # Check if Product with SKU already exists in catalog
            product = Product.objects.filter(sku=sku).first()
            if not product:
                base_slug = slugify(name)[:100] or "item"
                slug = base_slug
                idx = 1
                while Product.objects.filter(slug=slug).exists():
                    slug = f"{base_slug}-{idx}"
                    idx += 1

                product = Product.objects.create(
                    name=name,
                    sku=sku,
                    barcode=f"BAR-{sku}"[:128],
                    category=category,
                    slug=slug,
                    description=description,
                    mrp=mrp,
                    b2c_price=price,
                    b2b_price=price,
                    wholesale_price=price,
                    gst_percent=Decimal("0.00"),
                    track_inventory=True,
                    allow_oos=False,
                    is_physical=True,
                    weight_kg=Decimal("0.50"),
                    moq=1,
                    bulk_qty=1,
                    is_b2b_only=False,
                    is_online=is_online,
                    fast_moving=False,
                    low_stock_threshold=5,
                    is_active=True,
                )

            # Ensure inventory record if warehouse configured
            if vendor.primary_warehouse_id:
                inv, _ = WarehouseInventory.objects.get_or_create(
                    warehouse_id=vendor.primary_warehouse_id,
                    product=product,
                    defaults={"available_qty": stock, "reserved_qty": 0},
                )
                if inv.available_qty != stock:
                    inv.available_qty = stock
                    inv.save(update_fields=["available_qty", "updated_at"])

            # Create or update VendorProductListing for this vendor
            listing, created = VendorProductListing.objects.get_or_create(
                vendor=vendor,
                product=product,
                defaults={
                    "is_online": is_online,
                    "is_featured": is_featured,
                    "title": name,
                    "description": description,
                    "price_override": price,
                },
            )
            if not created:
                listing.is_online = is_online
                listing.is_featured = is_featured
                listing.title = name
                listing.description = description
                listing.price_override = price
                listing.save()

            messages.success(request, f"Product '{name}' created and added to vendor catalog.")
            return redirect(reverse("vendor-products", kwargs={"subdomain": vendor.subdomain}))
    else:
        form = VendorProductCreateForm()

    return render(
        request,
        "storefront/vendor_product_form.html",
        {
            **_vendor_admin_context(request=request, vendor=vendor, page="products", breadcrumb="Admin > Products > New"),
            "form": form,
            "action": "Create",
        },
    )


@login_required
def vendor_product_detail(request, subdomain: str, listing_id: int):
    vendor = _resolve_vendor_from_path(subdomain)
    ensure_vendor_access(request=request, vendor=vendor)
    listing = get_object_or_404(
        VendorProductListing.objects.select_related("product", "product__category"),
        vendor=vendor,
        id=listing_id,
    )

    inv_qty = None
    try:
        if vendor.primary_warehouse_id:
            inv = WarehouseInventory.objects.filter(warehouse_id=vendor.primary_warehouse_id, product_id=listing.product_id).first()
            inv_qty = inv.sellable_qty if inv else None
    except Exception:
        inv_qty = None

    return render(
        request,
        "storefront/vendor_product_detail.html",
        {
            **_vendor_admin_context(request=request, vendor=vendor, page="products", breadcrumb="Admin > Products > Detail"),
            "listing": listing,
            "inv_qty": inv_qty,
        },
    )


@login_required
@require_POST
def vendor_product_delete(request, subdomain: str, listing_id: int):
    vendor = _resolve_vendor_from_path(subdomain)
    ensure_vendor_access(request=request, vendor=vendor)
    listing = get_object_or_404(
        VendorProductListing.objects.select_related("product"),
        vendor=vendor,
        id=listing_id,
    )
    product_name = listing.product.name
    listing.delete()
    messages.success(request, f"Listing for '{product_name}' was deleted.")
    return redirect(reverse("vendor-products", kwargs={"subdomain": vendor.subdomain}))
'''

# Insert before vendor_product_edit
target_edit = "@login_required\ndef vendor_product_edit(request, subdomain: str, listing_id: int):"
assert target_edit in text, "target_edit not found"
text = text.replace(target_edit, new_views + "\n\n" + target_edit, 1)

with open(path, "w", encoding="utf-8") as f:
    f.write(text)

print("store_views.py successfully updated with product create, detail, and delete views.")

