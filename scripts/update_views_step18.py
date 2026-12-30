import os

path = r"C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem\reports\views.py"
with open(path, "r", encoding="utf-8") as f:
    text = f.read()

replacement = '''def sales_report(request):
    date_from, date_to = _date_range(request)
    party_id = (request.GET.get('party') or '').strip()
    txn_mode = (request.GET.get('mode') or '').strip().lower()
    q = (request.GET.get('q') or '').strip()

    sales = Transaction.objects.filter(party__owner=request.user, txn_type="credit").select_related("party").order_by("-date", "-id")
    if date_from:
        sales = sales.filter(date__gte=date_from)
    if date_to:
        sales = sales.filter(date__lte=date_to)
    if party_id and party_id.isdigit():
        sales = sales.filter(party_id=int(party_id))
    if txn_mode in ('cash', 'upi', 'online', 'bank', 'cheque'):
        sales = sales.filter(txn_mode=txn_mode)
    if q:
        sales = sales.filter(
            Q(party__name__icontains=q)
            | Q(notes__icontains=q)
            | Q(amount__icontains=q)
        )

    total_sales = sales.aggregate(
        total=Sum('amount')
    )['total'] or Decimal('0.00')

    parties = Party.objects.filter(owner=request.user).order_by("name")

    return render(request, 'reports/sales_report.html', {
        'sales': sales,
        'total_sales': total_sales,
        'date_from': date_from,
        'date_to': date_to,
        'selected_party': party_id,
        'selected_mode': txn_mode,
        'search_query': q,
        'parties': parties,
    })


@login_required
def purchase_report(request):
    date_from, date_to = _date_range(request)
    party_id = (request.GET.get('party') or '').strip()
    txn_mode = (request.GET.get('mode') or '').strip().lower()
    q = (request.GET.get('q') or '').strip()

    purchases = Transaction.objects.filter(party__owner=request.user, txn_type="debit").select_related("party").order_by("-date", "-id")
    if date_from:
        purchases = purchases.filter(date__gte=date_from)
    if date_to:
        purchases = purchases.filter(date__lte=date_to)
    if party_id and party_id.isdigit():
        purchases = purchases.filter(party_id=int(party_id))
    if txn_mode in ('cash', 'upi', 'online', 'bank', 'cheque'):
        purchases = purchases.filter(txn_mode=txn_mode)
    if q:
        purchases = purchases.filter(
            Q(party__name__icontains=q)
            | Q(notes__icontains=q)
            | Q(amount__icontains=q)
        )

    total_purchase = purchases.aggregate(
        total=Sum('amount')
    )['total'] or Decimal('0.00')

    parties = Party.objects.filter(owner=request.user).order_by("name")

    return render(request, 'reports/purchase_report.html', {
        'purchases': purchases,
        'total_purchase': total_purchase,
        'date_from': date_from,
        'date_to': date_to,
        'selected_party': party_id,
        'selected_mode': txn_mode,
        'search_query': q,
        'parties': parties,
    })


@login_required
def quotation_report(request):
    date_from, date_to = _date_range(request)
    party_id = (request.GET.get("party") or "").strip()
    status = (request.GET.get("status") or "").strip()
    q = (request.GET.get("q") or "").strip()

    parties = Party.objects.filter(owner=request.user).order_by("name")

    try:
        quotations = Quotation.objects.select_related("party").filter(party__owner=request.user).order_by("-date", "-id")
        if date_from:
            quotations = quotations.filter(date__gte=date_from)
        if date_to:
            quotations = quotations.filter(date__lte=date_to)
        if party_id and party_id.isdigit():
            quotations = quotations.filter(party_id=int(party_id))
        if status:
            quotations = quotations.filter(status=status)
        if q:
            quotations = quotations.filter(
                Q(quotation_number__icontains=q)
                | Q(party__name__icontains=q)
                | Q(remarks__icontains=q)
                | Q(total_amount__icontains=q)
            )

        money_field = DecimalField(max_digits=14, decimal_places=2)
        totals = quotations.aggregate(
            total=Coalesce(
                Sum("total_amount"),
                Value(0, output_field=money_field),
                output_field=money_field,
            )
        )
        total_amount = totals.get("total") or Decimal("0.00")
    except OperationalError:
        quotations = Quotation.objects.none()
        total_amount = Decimal("0.00")
        messages.error(request, "Quotation module database tables missing. Please run migrations.")

    return render(request, "reports/quotation_report.html", {
        "quotations": quotations,
        "parties": parties,
        "statuses": Quotation.Status.choices,
        "selected_party": party_id,
        "selected_status": status,
        "search_query": q,
        "total_amount": total_amount,
        "date_from": date_from,
        "date_to": date_to,
    })'''

start = text.find('def sales_report(request):')
end = text.find('@login_required\ndef low_stock(request):')
old_block = text[start:end]

assert 'def purchase_report' in old_block
assert 'def quotation_report' in old_block

text = text[:start] + replacement + '\n\n' + text[end:]
with open(path, 'w', encoding='utf-8') as f:
    f.write(text)
print('Successfully updated sales_report, purchase_report, and quotation_report in reports/views.py!')

