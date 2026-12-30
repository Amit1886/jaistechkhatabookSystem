import os

view_path = r"C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem\reports\views.py"
with open(view_path, "r", encoding="utf-8") as f:
    text = f.read()

# Replace party_ledger and outstanding in reports/views.py
old_views = """@login_required
def party_ledger(request):
    party_id = request.GET.get("party")
    date_from, date_to = _date_range(request)

    parties = Party.objects.filter(owner=request.user).order_by("name")
    transactions = Transaction.objects.none()

    if party_id:
        transactions = Transaction.objects.filter(party_id=party_id, party__owner=request.user).order_by("date", "id")
        if date_from:
            transactions = transactions.filter(date__gte=date_from)
        if date_to:
            transactions = transactions.filter(date__lte=date_to)

    return render(request, 'reports/party_ledger.html', {
        'parties': parties,
        'transactions': transactions,
        'selected_party': party_id,
        "date_from": date_from,
        "date_to": date_to,
    })


@login_required
def outstanding(request):
    parties = (
        Party.objects.filter(owner=request.user)
        .annotate(
            credit_total=Sum(
                Case(
                    When(transactions__txn_type="credit", then=F("transactions__amount")),
                    default=Value(0),
                    output_field=DecimalField(max_digits=12, decimal_places=2),
                )
            ),
            debit_total=Sum(
                Case(
                    When(transactions__txn_type="debit", then=F("transactions__amount")),
                    default=Value(0),
                    output_field=DecimalField(max_digits=12, decimal_places=2),
                )
            ),
        )
        .annotate(balance=F("debit_total") - F("credit_total"))
        .order_by("name")
    )

    return render(request, 'reports/outstanding.html', {
        'parties': parties
    })"""

new_views = """@login_required
def party_ledger(request):
    party_id = (request.GET.get("party") or "").strip()
    date_from, date_to = _date_range(request)
    q = (request.GET.get("q") or "").strip()
    txn_type = (request.GET.get("type") or "").strip().lower()
    voucher_type = (request.GET.get("voucher_type") or "").strip().lower()

    parties = Party.objects.filter(owner=request.user).order_by("name")
    selected_party_obj = None
    transactions = Transaction.objects.none()

    opening_balance = Decimal("0.00")
    total_debit = Decimal("0.00")
    total_credit = Decimal("0.00")
    closing_balance = Decimal("0.00")
    itemized_entries = []

    if party_id and party_id.isdigit():
        selected_party_obj = Party.objects.filter(id=int(party_id), owner=request.user).first()
        if selected_party_obj:
            # Authoritative opening balance calculation before date_from
            if date_from:
                op_txns = Transaction.objects.filter(
                    party=selected_party_obj,
                    party__owner=request.user,
                    date__lt=date_from
                ).aggregate(
                    d=Coalesce(Sum(Case(When(txn_type="debit", then=F("amount")), default=Value(0), output_field=DecimalField(max_digits=14, decimal_places=2))), Value(Decimal("0.00"))),
                    c=Coalesce(Sum(Case(When(txn_type="credit", then=F("amount")), default=Value(0), output_field=DecimalField(max_digits=14, decimal_places=2))), Value(Decimal("0.00"))),
                )
                opening_balance = (op_txns.get("d") or Decimal("0.00")) - (op_txns.get("c") or Decimal("0.00"))

            txns_qs = Transaction.objects.filter(
                party=selected_party_obj,
                party__owner=request.user
            ).order_by("date", "id")

            if date_from:
                txns_qs = txns_qs.filter(date__gte=date_from)
            if date_to:
                txns_qs = txns_qs.filter(date__lte=date_to)
            if txn_type in ["debit", "credit"]:
                txns_qs = txns_qs.filter(txn_type=txn_type)
            if voucher_type:
                txns_qs = txns_qs.filter(voucher_type__iexact=voucher_type)
            if q:
                txns_qs = txns_qs.filter(
                    Q(notes__icontains=q) |
                    Q(txn_mode__icontains=q) |
                    Q(voucher_type__icontains=q) |
                    Q(id__icontains=q)
                )

            transactions = txns_qs
            running = opening_balance
            for t in transactions:
                d_amt = t.amount if t.txn_type == "debit" else Decimal("0.00")
                c_amt = t.amount if t.txn_type == "credit" else Decimal("0.00")
                running += (d_amt - c_amt)
                total_debit += d_amt
                total_credit += c_amt
                itemized_entries.append({
                    "txn": t,
                    "debit": d_amt,
                    "credit": c_amt,
                    "running_balance": running,
                })
            closing_balance = running

    return render(request, 'reports/party_ledger.html', {
        'parties': parties,
        'selected_party': party_id,
        'selected_party_obj': selected_party_obj,
        'transactions': transactions,
        'itemized_entries': itemized_entries,
        'opening_balance': opening_balance,
        'total_debit': total_debit,
        'total_credit': total_credit,
        'closing_balance': closing_balance,
        'date_from': date_from,
        'date_to': date_to,
        'q': q,
        'selected_type': txn_type,
        'selected_voucher_type': voucher_type,
    })


@login_required
def outstanding(request):
    party_type_filter = (request.GET.get("party_type") or "").strip().lower()
    balance_status = (request.GET.get("status") or "").strip().lower()
    q = (request.GET.get("q") or "").strip()

    qs = Party.objects.filter(owner=request.user)

    if party_type_filter in ["customer", "supplier"]:
        qs = qs.filter(party_type__iexact=party_type_filter)
    if q:
        qs = qs.filter(Q(name__icontains=q) | Q(mobile__icontains=q))

    parties = (
        qs.annotate(
            credit_total=Coalesce(
                Sum(
                    Case(
                        When(transactions__txn_type="credit", then=F("transactions__amount")),
                        default=Value(0),
                        output_field=DecimalField(max_digits=12, decimal_places=2),
                    )
                ),
                Value(Decimal("0.00"), output_field=DecimalField(max_digits=12, decimal_places=2))
            ),
            debit_total=Coalesce(
                Sum(
                    Case(
                        When(transactions__txn_type="debit", then=F("transactions__amount")),
                        default=Value(0),
                        output_field=DecimalField(max_digits=12, decimal_places=2),
                    )
                ),
                Value(Decimal("0.00"), output_field=DecimalField(max_digits=12, decimal_places=2))
            ),
        )
        .annotate(balance=F("debit_total") - F("credit_total"))
        .order_by("name")
    )

    if balance_status == "receivable":
        parties = parties.filter(balance__gt=0)
    elif balance_status == "payable":
        parties = parties.filter(balance__lt=0)
    elif balance_status == "cleared":
        parties = parties.filter(balance=0)

    total_receivable = sum((p.balance for p in parties if p.balance > 0), Decimal("0.00"))
    total_payable = sum((-p.balance for p in parties if p.balance < 0), Decimal("0.00"))
    net_outstanding = total_receivable - total_payable

    return render(request, 'reports/outstanding.html', {
        'parties': parties,
        'party_type': party_type_filter,
        'balance_status': balance_status,
        'q': q,
        'total_receivable': total_receivable,
        'total_payable': total_payable,
        'net_outstanding': net_outstanding,
    })"""

assert old_views in text, "old_views block not found in reports/views.py"
text = text.replace(old_views, new_views)

with open(view_path, "w", encoding="utf-8") as f:
    f.write(text)
print("Successfully upgraded party_ledger and outstanding in reports/views.py!")

