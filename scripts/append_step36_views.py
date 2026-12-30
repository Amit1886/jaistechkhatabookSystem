"""
Append Retail Intelligence Views to reports/views.py cleanly
"""
views_to_append = '''

# ==============================================================================
# STEP 36: ADVANCED RETAIL INTELLIGENCE & BUSINESS ANALYTICS
# ==============================================================================
import csv
from django.http import HttpResponse, JsonResponse
from django.utils.dateparse import parse_date
from reports.services.retail_intelligence_engine import (
    get_complete_retail_intelligence,
    get_retail_sales_analytics,
    get_retail_profit_analytics,
    get_retail_inventory_intelligence,
    get_retail_customer_analytics,
    get_retail_staff_analytics,
    get_retail_branch_analytics,
)


@login_required
def retail_intelligence_dashboard_view(request):
    """
    Main Executive Retail Business Intelligence & Analytics Hub.
    Provides complete visibility into Sales trends, Profit margins, Inventory velocity,
    Customer cohorts, Staff performance, and Branch comparisons.
    """
    date_from_str = request.GET.get("from")
    date_to_str = request.GET.get("to")
    date_from = parse_date(date_from_str) if date_from_str else None
    date_to = parse_date(date_to_str) if date_to_str else None

    bi_data = get_complete_retail_intelligence(request.user, date_from=date_from, date_to=date_to)

    ctx = {
        "bi": bi_data,
        "active_date_from": bi_data["sales"]["date_from"],
        "active_date_to": bi_data["sales"]["date_to"],
    }
    return render(request, "reports/retail_intelligence_dashboard.html", ctx)


@login_required
def retail_intelligence_export_csv_view(request, dimension):
    """
    Export verified Retail BI data slices to safe CSV.
    """
    date_from_str = request.GET.get("from")
    date_to_str = request.GET.get("to")
    date_from = parse_date(date_from_str) if date_from_str else None
    date_to = parse_date(date_to_str) if date_to_str else None

    response = HttpResponse(content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = f'attachment; filename="billentra_retail_bi_{dimension}_{timezone.localdate():%Y%m%d}.csv"'
    writer = csv.writer(response)

    if dimension == "profit":
        prof = get_retail_profit_analytics(request.user, date_from, date_to)
        writer.writerow(["Product SKU", "Product Name", "Category", "Units Sold", "Revenue", "Estimated COGS", "Gross Profit", "Margin %"])
        for p in prof["products"]:
            writer.writerow([p["sku"], p["name"], p["category"], p["qty_sold"], p["revenue"], p["cogs"], p["profit"], p["margin_percent"]])
    elif dimension == "inventory":
        inv = get_retail_inventory_intelligence(request.user)
        writer.writerow(["SKU", "Name", "Category", "Current Stock", "Min Stock", "Valuation", "Units Sold 30D", "Velocity"])
        for p in (inv["fast_moving"] + inv["slow_moving"] + inv["non_moving"]):
            writer.writerow([p["sku"], p["name"], p["category"], p["stock"], p["min_stock"], p["valuation"], p["units_sold_30d"], p.get("velocity", "NORMAL")])
    elif dimension == "customers":
        cust = get_retail_customer_analytics(request.user)
        writer.writerow(["Customer Name", "Mobile", "Orders Count", "Lifetime Sales", "Outstanding Balance", "Customer Type"])
        for c in cust["top_customers"]:
            writer.writerow([c["name"], c["mobile"], c["orders_count"], c["lifetime_sales"], c["outstanding_balance"], "Returning" if c["is_returning"] else "New"])
    else:
        sales = get_retail_sales_analytics(request.user, date_from, date_to)
        writer.writerow(["Date", "Total Sales", "Invoice Count"])
        for d in sales["daily_trend"]:
            writer.writerow([d["date"], d["sales"], d["invoices"]])

    return response


@login_required
def retail_intelligence_api(request):
    """
    High-speed JSON endpoint powering dynamic charts, trendlines, and filter refreshes.
    """
    date_from_str = request.GET.get("from")
    date_to_str = request.GET.get("to")
    date_from = parse_date(date_from_str) if date_from_str else None
    date_to = parse_date(date_to_str) if date_to_str else None

    bi_data = get_complete_retail_intelligence(request.user, date_from=date_from, date_to=date_to)
    return JsonResponse({"ok": True, "data": bi_data})
'''

p = r"C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem\reports\views.py"
with open(p, "a", encoding="utf-8") as f:
    f.write(views_to_append)

print("Appended Step 36 Retail Intelligence views to reports/views.py.")

