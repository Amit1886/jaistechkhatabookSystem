from decimal import Decimal

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Sum, F, Q, Case, When, Value, DecimalField
from django.db.models.functions import Coalesce
from django.db.utils import OperationalError
from django.http import JsonResponse
from django.shortcuts import render, redirect, get_object_or_404
from django.urls import reverse
from django.utils.dateparse import parse_date
from django.utils.timezone import now
from django.utils.translation import gettext as _

from billing.services import user_has_feature
from khataapp.models import Party, Transaction
from commerce.models import Invoice, Payment
from accounts.models import Expense
from core_settings.models import FeatureSettings
from khataapp.models import CreditAccount, CreditSettings
from commerce.models import Product, StockEntry, Quotation, Category, Warehouse
from ledger.models import LedgerAccount
from ledger.services import reporting as gl_reports
from reports.forms import ChecklistForm, ChecklistItemForm, QueryTicketForm
from reports.models import Checklist, ChecklistItem, QueryTicket
from apps.platform.identity.models import AuditLog, TenantMembership


# Create your views here.
def _date_range(request):
    date_from = parse_date(request.GET.get("from") or "")
    date_to = parse_date(request.GET.get("to") or "")
    return date_from, date_to


@login_required
def stock_summary(request):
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
    })


def save_sale(product, qty, party, amount):
    Transaction.objects.create(
        party=party,
        txn_type='credit',
        txn_mode='cash',
        amount=amount,
        date=now().date(),
        voucher_type="stock_sale",
        created_by=getattr(party, "owner", None),
    )

    StockEntry.objects.create(
        product=product,
        quantity=qty,
        entry_type='OUT',
        date=now().date()
    )

@login_required
def all_transactions(request):
    date_from, date_to = _date_range(request)
    party_id = (request.GET.get('party') or '').strip()
    txn_type = (request.GET.get('type') or '').strip().lower()
    txn_mode = (request.GET.get('mode') or '').strip().lower()
    q = (request.GET.get('q') or '').strip()

    transactions = Transaction.objects.select_related('party').filter(party__owner=request.user).order_by('-date', '-id')
    if date_from:
        transactions = transactions.filter(date__gte=date_from)
    if date_to:
        transactions = transactions.filter(date__lte=date_to)
    if party_id and party_id.isdigit():
        transactions = transactions.filter(party_id=int(party_id))
    if txn_type in ('credit', 'debit'):
        transactions = transactions.filter(txn_type=txn_type)
    if txn_mode in ('cash', 'upi', 'online', 'bank', 'cheque'):
        transactions = transactions.filter(txn_mode=txn_mode)
    if q:
        transactions = transactions.filter(
            Q(party__name__icontains=q)
            | Q(notes__icontains=q)
            | Q(amount__icontains=q)
        )

    totals = transactions.aggregate(
        credit_total=Sum(
            Case(
                When(txn_type='credit', then=F('amount')),
                default=Value(0),
                output_field=DecimalField(max_digits=12, decimal_places=2),
            )
        ),
        debit_total=Sum(
            Case(
                When(txn_type='debit', then=F('amount')),
                default=Value(0),
                output_field=DecimalField(max_digits=12, decimal_places=2),
            )
        ),
    )
    parties = Party.objects.filter(owner=request.user).order_by('name')

    return render(request, 'reports/all_transactions.html', {
        'transactions': transactions,
        'credit_total': totals.get('credit_total') or Decimal('0.00'),
        'debit_total': totals.get('debit_total') or Decimal('0.00'),
        'date_from': date_from,
        'date_to': date_to,
        'selected_party': party_id,
        'selected_type': txn_type,
        'selected_mode': txn_mode,
        'search_query': q,
        'parties': parties,
    })


@login_required
def cash_book(request):
    date_from, date_to = _date_range(request)
    party_id = (request.GET.get('party') or '').strip()
    txn_type = (request.GET.get('type') or '').strip().lower()
    q = (request.GET.get('q') or '').strip()

    transactions = Transaction.objects.filter(party__owner=request.user, txn_mode='cash').select_related('party').order_by('-date', '-id')
    if date_from:
        transactions = transactions.filter(date__gte=date_from)
    if date_to:
        transactions = transactions.filter(date__lte=date_to)
    if party_id and party_id.isdigit():
        transactions = transactions.filter(party_id=int(party_id))
    if txn_type in ('credit', 'debit'):
        transactions = transactions.filter(txn_type=txn_type)
    if q:
        transactions = transactions.filter(
            Q(party__name__icontains=q)
            | Q(notes__icontains=q)
            | Q(amount__icontains=q)
        )

    total_in = transactions.filter(txn_type='credit').aggregate(
        total=Sum('amount')
    )['total'] or Decimal('0.00')

    total_out = transactions.filter(txn_type='debit').aggregate(
        total=Sum('amount')
    )['total'] or Decimal('0.00')

    parties = Party.objects.filter(owner=request.user).order_by('name')

    return render(request, 'reports/cash_book.html', {
        'transactions': transactions,
        'total_in': total_in,
        'total_out': total_out,
        'balance': total_in - total_out,
        'date_from': date_from,
        'date_to': date_to,
        'selected_party': party_id,
        'selected_type': txn_type,
        'search_query': q,
        'parties': parties,
    })


@login_required
def voucher_report(request):
    date_from, date_to = _date_range(request)
    party_id = (request.GET.get('party') or '').strip()
    txn_type = (request.GET.get('type') or '').strip().lower()
    txn_mode = (request.GET.get('mode') or '').strip().lower()
    q = (request.GET.get('q') or '').strip()

    vouchers = Transaction.objects.filter(party__owner=request.user).select_related('party').order_by('-date', '-id')
    if date_from:
        vouchers = vouchers.filter(date__gte=date_from)
    if date_to:
        vouchers = vouchers.filter(date__lte=date_to)
    if party_id and party_id.isdigit():
        vouchers = vouchers.filter(party_id=int(party_id))
    if txn_type in ('credit', 'debit'):
        vouchers = vouchers.filter(txn_type=txn_type)
    if txn_mode in ('cash', 'upi', 'online', 'bank', 'cheque'):
        vouchers = vouchers.filter(txn_mode=txn_mode)
    if q:
        vouchers = vouchers.filter(
            Q(party__name__icontains=q)
            | Q(notes__icontains=q)
            | Q(amount__icontains=q)
        )

    totals = vouchers.aggregate(
        total_credit=Sum(
            Case(
                When(txn_type='credit', then=F('amount')),
                default=Value(0),
                output_field=DecimalField(max_digits=12, decimal_places=2),
            )
        ),
        total_debit=Sum(
            Case(
                When(txn_type='debit', then=F('amount')),
                default=Value(0),
                output_field=DecimalField(max_digits=12, decimal_places=2),
            )
        ),
    )
    parties = Party.objects.filter(owner=request.user).order_by('name')

    return render(request, 'reports/voucher_report.html', {
        'vouchers': vouchers,
        'total_credit': totals.get('total_credit') or Decimal('0.00'),
        'total_debit': totals.get('total_debit') or Decimal('0.00'),
        'date_from': date_from,
        'date_to': date_to,
        'selected_party': party_id,
        'selected_type': txn_type,
        'selected_mode': txn_mode,
        'search_query': q,
        'parties': parties,
    })


@login_required
def sales_report(request):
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
    })

@login_required
def low_stock(request):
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
    })


@login_required
def party_ledger(request):
    party_id = (request.GET.get("party") or "").strip()
    date_from, date_to = _date_range(request)
    q = (request.GET.get("q") or "").strip()
    txn_type = (request.GET.get("type") or "").strip().lower()
    voucher_type = (request.GET.get("voucher_type") or "").strip().lower()

    # Handle invalid date range where from > to
    if date_from and date_to and date_from > date_to:
        date_from, date_to = date_to, date_from

    parties = Party.objects.filter(owner=request.user).order_by("name")
    selected_party_obj = None

    opening_balance = Decimal("0.00")
    total_debit = Decimal("0.00")
    total_credit = Decimal("0.00")
    closing_balance = Decimal("0.00")
    itemized_entries = []

    if party_id and party_id.isdigit():
        # Scoped strictly to the authenticated user's tenant
        selected_party_obj = Party.objects.filter(id=int(party_id), owner=request.user).first()
        if selected_party_obj:
            # Base opening balance from party master (DR positive, CR negative)
            base_op = Decimal(str(selected_party_obj.opening_balance or 0))
            if getattr(selected_party_obj, "balance_type", "DR") == "CR":
                base_op = -base_op

            from ledger.models import LedgerEntry
            from commerce.models import Payment

            # Check if this party has authoritative LedgerEntry records
            has_ledger_entries = LedgerEntry.objects.filter(
                party=selected_party_obj,
                transaction__owner=request.user
            ).exists()

            if has_ledger_entries:
                # Prior transactions before date_from (for period opening balance)
                if date_from:
                    prior_agg = LedgerEntry.objects.filter(
                        party=selected_party_obj,
                        transaction__owner=request.user,
                        transaction__date__lt=date_from
                    ).aggregate(
                        d=Coalesce(Sum("debit", output_field=DecimalField(max_digits=14, decimal_places=2)), Value(Decimal("0.00"))),
                        c=Coalesce(Sum("credit", output_field=DecimalField(max_digits=14, decimal_places=2)), Value(Decimal("0.00"))),
                    )
                    opening_balance = base_op + (prior_agg.get("d") or Decimal("0.00")) - (prior_agg.get("c") or Decimal("0.00"))
                else:
                    opening_balance = base_op

                # Period Ledger Entries
                le_qs = LedgerEntry.objects.filter(
                    party=selected_party_obj,
                    transaction__owner=request.user
                ).select_related("transaction")

                if date_from:
                    le_qs = le_qs.filter(transaction__date__gte=date_from)
                if date_to:
                    le_qs = le_qs.filter(transaction__date__lte=date_to)

                # Type filter: debit vs credit
                if txn_type == "debit":
                    le_qs = le_qs.filter(debit__gt=0)
                elif txn_type == "credit":
                    le_qs = le_qs.filter(credit__gt=0)

                # Voucher type filter
                if voucher_type:
                    le_qs = le_qs.filter(transaction__voucher_type__iexact=voucher_type)

                # Search query (q) filter
                if q:
                    q_filter = (
                        Q(transaction__reference_no__icontains=q) |
                        Q(transaction__narration__icontains=q) |
                        Q(description__icontains=q) |
                        Q(transaction__voucher_type__icontains=q)
                    )
                    if q.isdigit():
                        q_filter |= (
                            Q(id=int(q)) |
                            Q(transaction__id=int(q)) |
                            Q(transaction__reference_id=int(q))
                        )
                    le_qs = le_qs.filter(q_filter)

                le_qs = le_qs.order_by("transaction__date", "transaction__id", "id")

                # Pre-fetch referenced payment methods for clean UI display
                payment_ref_ids = [
                    e.transaction.reference_id
                    for e in le_qs
                    if e.transaction.reference_type == "commerce.Payment" and e.transaction.reference_id
                ]
                payment_map = {}
                if payment_ref_ids:
                    payment_map = {
                        p.id: p
                        for p in Payment.objects.filter(id__in=payment_ref_ids)
                    }

                running = opening_balance
                for e in le_qs:
                    tx = e.transaction
                    d_amt = e.debit or Decimal("0.00")
                    c_amt = e.credit or Decimal("0.00")
                    running += (d_amt - c_amt)
                    total_debit += d_amt
                    total_credit += c_amt

                    # Determine payment/txn mode
                    mode_display = "-"
                    if tx.reference_type == "commerce.Payment" and tx.reference_id in payment_map:
                        mode_display = payment_map[tx.reference_id].method or "Payment"
                    elif tx.voucher_type == "sales_invoice":
                        mode_display = "Invoice"
                    elif tx.voucher_type:
                        mode_display = tx.voucher_type.replace("_", " ").title()

                    # Determine action URL
                    action_url = ""
                    if tx.reference_type == "commerce.Invoice" and tx.reference_id:
                        action_url = reverse("commerce:invoice_view", args=[tx.reference_id])
                    elif tx.reference_type == "commerce.Payment" and tx.reference_id:
                        action_url = reverse("commerce:payment_view", args=[tx.reference_id])
                    elif tx.reference_type == "khataapp.Transaction" and tx.reference_id:
                        action_url = reverse("khataapp:transaction_view", args=[tx.reference_id])
                    elif tx.reference_type == "accounts.Expense" and tx.reference_id:
                        action_url = reverse("accounts:expense_view", args=[tx.reference_id])

                    itemized_entries.append({
                        "id": tx.reference_id or tx.id,
                        "date": tx.date,
                        "voucher_type": tx.voucher_type or ("Debit" if d_amt > 0 else "Credit"),
                        "txn_mode": mode_display,
                        "reference_no": tx.reference_no,
                        "notes": tx.narration or e.description or "-",
                        "debit": d_amt,
                        "credit": c_amt,
                        "running_balance": running,
                        "action_url": action_url,
                    })

                closing_balance = running

            else:
                # Fallback to KhataTransaction for legacy standalone khata records
                if date_from:
                    op_txns = Transaction.objects.filter(
                        party=selected_party_obj,
                        party__owner=request.user,
                        is_deleted=False,
                        date__lt=date_from
                    ).aggregate(
                        d=Coalesce(Sum(Case(When(txn_type="debit", then=F("amount")), default=Value(0), output_field=DecimalField(max_digits=14, decimal_places=2))), Value(Decimal("0.00"))),
                        c=Coalesce(Sum(Case(When(txn_type="credit", then=F("amount")), default=Value(0), output_field=DecimalField(max_digits=14, decimal_places=2))), Value(Decimal("0.00"))),
                    )
                    opening_balance = base_op + (op_txns.get("d") or Decimal("0.00")) - (op_txns.get("c") or Decimal("0.00"))
                else:
                    opening_balance = base_op

                txns_qs = Transaction.objects.filter(
                    party=selected_party_obj,
                    party__owner=request.user,
                    is_deleted=False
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

                running = opening_balance
                for t in txns_qs:
                    d_amt = t.amount if t.txn_type == "debit" else Decimal("0.00")
                    c_amt = t.amount if t.txn_type == "credit" else Decimal("0.00")
                    running += (d_amt - c_amt)
                    total_debit += d_amt
                    total_credit += c_amt
                    itemized_entries.append({
                        "id": t.id,
                        "date": t.date,
                        "voucher_type": t.voucher_type or t.txn_type,
                        "txn_mode": t.txn_mode or "-",
                        "reference_no": f"TX-{t.id}",
                        "notes": t.notes or "-",
                        "debit": d_amt,
                        "credit": c_amt,
                        "running_balance": running,
                        "action_url": reverse("khataapp:transaction_view", args=[t.id]),
                    })

                closing_balance = running

    return render(request, 'reports/party_ledger.html', {
        'parties': parties,
        'selected_party': party_id,
        'selected_party_obj': selected_party_obj,
        'transactions': itemized_entries,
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
    })


@login_required
def balance_sheet_view(request):
    """
    Step 73.47: Authoritative Balance Sheet View using General Ledger reporting service.
    """
    from decimal import Decimal
    from django.utils import timezone
    from ledger.services import reporting as gl_reports

    today = timezone.now().date()
    as_of_raw = request.GET.get("as_of")
    as_of = parse_date(as_of_raw) if as_of_raw else today

    # Fetch authoritative balance sheet data from GL service
    bs_data = gl_reports.balance_sheet(owner=request.user, as_of=as_of)

    # Handle structure whether dict or list
    raw_assets = bs_data.get("assets")
    if isinstance(raw_assets, list):
        assets_lines = raw_assets
        total_assets = Decimal(str(bs_data.get("total_assets") or "0.00"))
    elif isinstance(raw_assets, dict):
        assets_lines = raw_assets.get("lines", [])
        total_assets = Decimal(str(raw_assets.get("total") or bs_data.get("total_assets") or "0.00"))
    else:
        assets_lines = []
        total_assets = Decimal("0.00")

    raw_liab = bs_data.get("liabilities")
    if isinstance(raw_liab, list):
        liabilities_lines = raw_liab
        total_liabilities = Decimal(str(bs_data.get("total_liabilities") or "0.00"))
    elif isinstance(raw_liab, dict):
        liabilities_lines = raw_liab.get("lines", [])
        total_liabilities = Decimal(str(raw_liab.get("total") or bs_data.get("total_liabilities") or "0.00"))
    else:
        liabilities_lines = []
        total_liabilities = Decimal("0.00")

    raw_eq = bs_data.get("equity")
    if isinstance(raw_eq, list):
        equity_lines = raw_eq
        total_equity = Decimal(str(bs_data.get("total_equity") or "0.00"))
        net_profit = Decimal(str(bs_data.get("net_profit") or "0.00"))
    elif isinstance(raw_eq, dict):
        equity_lines = raw_eq.get("lines", [])
        total_equity = Decimal(str(raw_eq.get("total") or bs_data.get("total_equity") or "0.00"))
        net_profit = Decimal(str(raw_eq.get("net_profit_period") or bs_data.get("net_profit") or "0.00"))
    else:
        equity_lines = []
        total_equity = Decimal("0.00")
        net_profit = Decimal("0.00")

    liabilities_and_equity = total_liabilities + total_equity + net_profit
    is_balanced = abs(total_assets - liabilities_and_equity) < Decimal("0.01")

    return render(request, "reports/balance_sheet.html", {
        "as_of": as_of,
        "assets_lines": assets_lines,
        "liabilities_lines": liabilities_lines,
        "equity_lines": equity_lines,
        "total_assets": total_assets,
        "total_liabilities": total_liabilities,
        "total_equity": total_equity,
        "net_profit": net_profit,
        "liabilities_and_equity": liabilities_and_equity,
        "is_balanced": is_balanced,
    })


@login_required
def profit_loss(request):
    date_from, date_to = _date_range(request)
    txns = Transaction.objects.filter(party__owner=request.user)
    if date_from:
        txns = txns.filter(date__gte=date_from)
    if date_to:
        txns = txns.filter(date__lte=date_to)

    income = txns.filter(txn_type="credit").aggregate(total=Sum("amount"))["total"] or Decimal("0.00")

    expense = txns.filter(txn_type="debit").aggregate(total=Sum("amount"))["total"] or Decimal("0.00")

    return render(request, 'reports/profit_loss.html', {
        'income': income,
        'expense': expense,
        'profit': income - expense,
        "date_from": date_from,
        "date_to": date_to,
    })


@login_required
def day_book(request):
    selected = parse_date(request.GET.get('date') or '') or now().date()
    party_id = (request.GET.get('party') or '').strip()
    txn_type = (request.GET.get('type') or '').strip().lower()
    txn_mode = (request.GET.get('mode') or '').strip().lower()
    q = (request.GET.get('q') or '').strip()

    transactions = Transaction.objects.filter(party__owner=request.user, date=selected).select_related('party').order_by('-id')
    if party_id and party_id.isdigit():
        transactions = transactions.filter(party_id=int(party_id))
    if txn_type in ('credit', 'debit'):
        transactions = transactions.filter(txn_type=txn_type)
    if txn_mode in ('cash', 'upi', 'online', 'bank', 'cheque'):
        transactions = transactions.filter(txn_mode=txn_mode)
    if q:
        transactions = transactions.filter(
            Q(party__name__icontains=q)
            | Q(notes__icontains=q)
            | Q(amount__icontains=q)
        )

    totals = transactions.aggregate(
        credit_total=Sum(
            Case(
                When(txn_type='credit', then=F('amount')),
                default=Value(0),
                output_field=DecimalField(max_digits=12, decimal_places=2),
            )
        ),
        debit_total=Sum(
            Case(
                When(txn_type='debit', then=F('amount')),
                default=Value(0),
                output_field=DecimalField(max_digits=12, decimal_places=2),
            )
        ),
    )
    parties = Party.objects.filter(owner=request.user).order_by('name')

    return render(request, 'reports/day_book.html', {
        'transactions': transactions,
        'date': selected,
        'credit_total': totals.get('credit_total') or Decimal('0.00'),
        'debit_total': totals.get('debit_total') or Decimal('0.00'),
        'selected_party': party_id,
        'selected_type': txn_type,
        'selected_mode': txn_mode,
        'search_query': q,
        'parties': parties,
    })

@login_required
def audit_trail(request):
    date_from, date_to = _date_range(request)
    action = (request.GET.get("action") or "").strip()
    object_type = (request.GET.get("object_type") or "").strip()
    q = (request.GET.get("q") or "").strip()

    tenant_ids = list(
        TenantMembership.objects.filter(user=request.user, is_active=True).values_list("tenant_id", flat=True)
    )
    audit_logs = AuditLog.objects.select_related("tenant", "user").order_by("-created_at")
    if tenant_ids:
        audit_logs = audit_logs.filter(Q(tenant_id__in=tenant_ids) | Q(user=request.user))
    elif not request.user.is_superuser:
        audit_logs = audit_logs.filter(user=request.user)

    if date_from:
        audit_logs = audit_logs.filter(created_at__date__gte=date_from)
    if date_to:
        audit_logs = audit_logs.filter(created_at__date__lte=date_to)
    if action:
        audit_logs = audit_logs.filter(action__icontains=action)
    if object_type:
        audit_logs = audit_logs.filter(object_type__icontains=object_type)
    if q:
        audit_logs = audit_logs.filter(
            Q(action__icontains=q)
            | Q(object_type__icontains=q)
            | Q(object_id__icontains=q)
            | Q(user__username__icontains=q)
            | Q(user__email__icontains=q)
        )

    audit_logs = audit_logs[:300]
    return render(
        request,
        "reports/audit_trail.html",
        {
            "audit_logs": audit_logs,
            "date_from": date_from,
            "date_to": date_to,
            "action": action,
            "object_type": object_type,
            "q": q,
        },
    )


def _require_feature(request, feature_key: str, feature_label: str):
    if user_has_feature(request.user, feature_key):
        return None
    return render(request, "core/upgrade_required.html", {"feature_label": feature_label}, status=403)


@login_required
def account_summary(request):
    denied = _require_feature(request, "reports.account_summary", "Account Summary")
    if denied:
        return denied

    try:
        money_field = DecimalField(max_digits=14, decimal_places=2)
        accounts = (
            LedgerAccount.objects.filter(owner=request.user)
            .values("id", "code", "name", "account_type", "is_system")
            .annotate(
                debit=Coalesce(Sum("entries__debit"), Value(0, output_field=money_field)),
                credit=Coalesce(Sum("entries__credit"), Value(0, output_field=money_field)),
            )
            .annotate(balance=F("debit") - F("credit"))
            .order_by("code")
        )
    except OperationalError:
        messages.warning(request, "Ledger tables not ready. Run migrations to enable this report.")
        accounts = []

    return render(request, "reports/modules/account_summary.html", {"accounts": accounts})


@login_required
def inventory_summary(request):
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
    )


@login_required
def gst_report(request):
    denied = _require_feature(request, "reports.gst_report", "GST Report")
    if denied:
        return denied

    date_from = parse_date(request.GET.get("from") or "") or (now().date().replace(day=1))
    date_to = parse_date(request.GET.get("to") or "") or now().date()
    try:
        data = gl_reports.gst_summary_gstr1_base(owner=request.user, date_from=date_from, date_to=date_to)
    except OperationalError:
        messages.warning(request, "Ledger tables not ready. Run migrations to enable this report.")
        data = {"summary": [], "invoices": []}
    return render(
        request,
        "reports/modules/gst_report.html",
        {
            "date_from": date_from,
            "date_to": date_to,
            "summary": data.get("summary", []),
            "invoices": data.get("invoices", []),
        },
    )


@login_required
def mis_report(request):
    denied = _require_feature(request, "reports.mis_report", "MIS Report")
    if denied:
        return denied

    date_from, date_to = _date_range(request)
    txns = Transaction.objects.filter(party__owner=request.user)
    if date_from:
        txns = txns.filter(date__gte=date_from)
    if date_to:
        txns = txns.filter(date__lte=date_to)

    income = txns.filter(txn_type="credit").aggregate(total=Sum("amount"))["total"] or Decimal("0.00")
    expense = txns.filter(txn_type="debit").aggregate(total=Sum("amount"))["total"] or Decimal("0.00")

    return render(
        request,
        "reports/modules/mis_report.html",
        {
            "date_from": date_from,
            "date_to": date_to,
            "income": income,
            "expense": expense,
            "profit": income - expense,
        },
    )


@login_required
def interest_calculation(request):
    denied = _require_feature(request, "reports.interest_calculation", "Interest Calculation")
    if denied:
        return denied

    settings_obj = CreditSettings.objects.order_by("-created_at").first()
    annual_rate = (settings_obj.interest_rate if settings_obj else Decimal("0.00")) or Decimal("0.00")

    accounts = (
        CreditAccount.objects.select_related("party")
        .filter(party__owner=request.user)
        .order_by("party__name")
    )

    rows = []
    for acc in accounts:
        outstanding = (acc.outstanding or Decimal("0.00"))
        monthly_interest = (outstanding * annual_rate / Decimal("100.00")) / Decimal("12.00")
        rows.append(
            {
                "party": acc.party.name,
                "outstanding": outstanding,
                "annual_rate": annual_rate,
                "monthly_interest": monthly_interest.quantize(Decimal("0.01")),
            }
        )

    return render(
        request,
        "reports/modules/interest_calculation.html",
        {"annual_rate": annual_rate, "rows": rows},
    )


@login_required
def checklist_list(request):
    denied = _require_feature(request, "system.checklist", "Checklist System")
    if denied:
        return denied

    if request.method == "POST":
        form = ChecklistForm(request.POST)
        if form.is_valid():
            checklist = form.save(commit=False)
            checklist.owner = request.user
            checklist.save()
            messages.success(request, "Checklist saved.")
            return redirect("reports:checklist_list")
    else:
        form = ChecklistForm()

    checklists = Checklist.objects.filter(owner=request.user).prefetch_related("items").order_by("-created_at")
    return render(request, "reports/checklist_list.html", {"form": form, "checklists": checklists})


@login_required
def checklist_detail(request, checklist_id: int):
    denied = _require_feature(request, "system.checklist", "Checklist System")
    if denied:
        return denied

    checklist = get_object_or_404(Checklist, id=checklist_id, owner=request.user)

    if request.method == "POST":
        item_form = ChecklistItemForm(request.POST)
        if item_form.is_valid():
            item = item_form.save(commit=False)
            item.checklist = checklist
            item.sort_order = checklist.items.count()
            item.save()
            messages.success(request, "Item saved.")
            return redirect("reports:checklist_detail", checklist_id=checklist.id)
    else:
        item_form = ChecklistItemForm()

    items = checklist.items.all().order_by("sort_order", "id")
    return render(
        request,
        "reports/checklist_detail.html",
        {"checklist": checklist, "items": items, "item_form": item_form},
    )


@login_required
def checklist_item_toggle(request, checklist_id: int, item_id: int):
    denied = _require_feature(request, "system.checklist", "Checklist System")
    if denied:
        return denied

    if request.method != "POST":
        return JsonResponse({"ok": False, "error": "POST required"}, status=405)

    checklist = get_object_or_404(Checklist, id=checklist_id, owner=request.user)
    item = get_object_or_404(ChecklistItem, id=item_id, checklist=checklist)
    item.is_done = not bool(item.is_done)
    item.save(update_fields=["is_done", "updated_at"])

    wants_json = "application/json" in (request.headers.get("Accept") or "") or (request.headers.get("X-Requested-With") == "XMLHttpRequest")
    if wants_json:
        return JsonResponse({"ok": True, "is_done": item.is_done})

    messages.success(request, "Item updated.")
    return redirect("reports:checklist_detail", checklist_id=checklist.id)


@login_required
def query_list(request):
    denied = _require_feature(request, "system.query", "Query System")
    if denied:
        return denied

    tickets = QueryTicket.objects.filter(owner=request.user).order_by("-created_at")
    return render(request, "reports/query_list.html", {"tickets": tickets})


@login_required
def query_create(request):
    denied = _require_feature(request, "system.query", "Query System")
    if denied:
        return denied

    if request.method == "POST":
        form = QueryTicketForm(request.POST)
        if form.is_valid():
            ticket = form.save(commit=False)
            ticket.owner = request.user
            ticket.save()
            messages.success(request, "Query saved.")
            return redirect("reports:query_detail", ticket_id=ticket.id)
    else:
        form = QueryTicketForm()

    return render(request, "reports/query_form.html", {"form": form})


@login_required
def query_detail(request, ticket_id: int):
    denied = _require_feature(request, "system.query", "Query System")
    if denied:
        return denied

    ticket = get_object_or_404(QueryTicket, id=ticket_id, owner=request.user)

    if request.method == "POST":
        form = QueryTicketForm(request.POST, instance=ticket)
        if form.is_valid():
            form.save()
            messages.success(request, "Query updated.")
            return redirect("reports:query_detail", ticket_id=ticket.id)
    else:
        form = QueryTicketForm(instance=ticket)

    return render(request, "reports/query_detail.html", {"ticket": ticket, "form": form})


# ==============================================================================
# STEP 36: ADVANCED RETAIL INTELLIGENCE & BUSINESS ANALYTICS
# ==============================================================================
import csv
from django.utils import timezone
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
        writer.writerow([_("Product SKU"), _("Product Name"), _("Category"), _("Units Sold"), _("Revenue"), _("Estimated COGS"), _("Gross Profit"), _("Margin %")])
        for p in prof["products"]:
            writer.writerow([p["sku"], p["name"], p["category"], p["qty_sold"], p["revenue"], p["cogs"], p["profit"], p["margin_percent"]])
    elif dimension == "inventory":
        inv = get_retail_inventory_intelligence(request.user)
        writer.writerow([_("SKU"), _("Name"), _("Category"), _("Current Stock"), _("Min Stock"), _("Valuation"), _("Units Sold 30D"), _("Velocity")])
        for p in (inv["fast_moving"] + inv["slow_moving"] + inv["non_moving"]):
            writer.writerow([p["sku"], p["name"], p["category"], p["stock"], p["min_stock"], p["valuation"], p["units_sold_30d"], p.get("velocity", "NORMAL")])
    elif dimension == "customers":
        cust = get_retail_customer_analytics(request.user)
        writer.writerow([_("Customer Name"), _("Mobile"), _("Orders Count"), _("Lifetime Sales"), _("Outstanding Balance"), _("Customer Type")])
        for c in cust["top_customers"]:
            writer.writerow([c["name"], c["mobile"], c["orders_count"], c["lifetime_sales"], c["outstanding_balance"], _("Returning") if c["is_returning"] else _("New")])
    else:
        sales = get_retail_sales_analytics(request.user, date_from, date_to)
        writer.writerow([_("Date"), _("Total Sales"), _("Invoice Count")])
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

# ==============================================================================
# STEP 37: BUSINESS AUTOMATION, ALERTS & DECISION SUPPORT CENTER
# ==============================================================================
from notifications.models import Notification
from notifications.services import notification_service
from reports.services.business_automation_engine import (
    run_all_business_evaluators,
    generate_actionable_recommendations,
)


@login_required
def business_alerts_center_view(request):
    """
    Managerial Business Automation & Alert Center.
    Aggregates high-priority business alerts, actionable recommendations, and alert history.
    """
    user = request.user
    priority_filter = (request.GET.get("priority") or "").strip().lower()
    status_filter = (request.GET.get("status") or "").strip().lower()

    # Query notifications belonging to current user/merchant
    if user.is_superuser:
        alerts_qs = Notification.objects.filter(source="business_automation")
    else:
        alerts_qs = Notification.objects.filter(recipient=user, source="business_automation")

    if priority_filter in ["critical", "high", "medium", "low"]:
        alerts_qs = alerts_qs.filter(priority=priority_filter)

    if status_filter == "unread":
        alerts_qs = alerts_qs.filter(read_at__isnull=True)
    elif status_filter == "read":
        alerts_qs = alerts_qs.filter(read_at__isnull=False)

    alerts = alerts_qs.order_by("-created_at")[:100]

    # Rule-based decision support recommendations
    recommendations = generate_actionable_recommendations(user)

    # Counts
    unread_count = alerts_qs.filter(read_at__isnull=True).count()
    critical_count = alerts_qs.filter(priority="critical", read_at__isnull=True).count()
    warning_count = alerts_qs.filter(priority="high", read_at__isnull=True).count()

    ctx = {
        "alerts": alerts,
        "recommendations": recommendations,
        "unread_count": unread_count,
        "critical_count": critical_count,
        "warning_count": warning_count,
        "active_priority": priority_filter,
        "active_status": status_filter,
    }
    return render(request, "reports/business_alerts_center.html", ctx)


@login_required
def acknowledge_alert_api(request, alert_id):
    """
    Safe POST API to acknowledge / mark an alert as read.
    Enforces strict ownership check.
    """
    if request.method != "POST":
        return JsonResponse({"ok": False, "error": "Method not allowed. Use POST."}, status=405)

    if request.user.is_superuser:
        alert = get_object_or_404(Notification, id=alert_id)
    else:
        alert = get_object_or_404(Notification, id=alert_id, recipient=request.user)

    alert.mark_read()
    return JsonResponse({
        "ok": True,
        "alert_id": alert.id,
        "status": alert.status,
        "read_at": alert.read_at.isoformat() if alert.read_at else None,
    })


@login_required
def trigger_alert_evaluation_api(request):
    """
    Manually triggers evaluation of business rules for the current user.
    """
    if request.method != "POST":
        return JsonResponse({"ok": False, "error": "Method not allowed. Use POST."}, status=405)

    res = run_all_business_evaluators(request.user, notify=True)
    return JsonResponse({"ok": True, "evaluated": list(res.keys())})


# ==============================================================================
# ROJ NAMCHA, BANK BOOK & RECEIPT REPORT (Master Reports Module)
# ==============================================================================

@login_required
def roj_namcha(request):
    """
    Roj Namcha — Master Daily Financial Register across all channels (Cash + Bank + Online).
    Provides KPI summaries, payment mode breakdowns, party-wise billing/paid/bakaya,
    and a unified transaction timeline.
    """
    feature_setting = FeatureSettings.objects.filter(feature="roj_namcha").first()
    is_feature_enabled = feature_setting.enabled if feature_setting else True

    selected_date_str = request.GET.get("date") or ""
    selected_date = parse_date(selected_date_str) if selected_date_str else now().date()
    if not selected_date:
        selected_date = now().date()

    selected_party_id = (request.GET.get("party") or "").strip()
    selected_mode = (request.GET.get("mode") or "").strip().lower()
    search_query = (request.GET.get("q") or "").strip()

    # 1. Fetch Commerce Payments on selected_date for user's orders
    pay_qs = Payment.objects.filter(
        invoice__order__owner=request.user,
        created_at__date=selected_date,
        is_deleted=False
    ).select_related("invoice__order__party")

    # 2. Fetch Khataapp Transactions on selected_date
    txn_qs = Transaction.objects.filter(
        party__owner=request.user,
        date=selected_date
    ).select_related("party")

    # 3. Fetch Accounts Expenses on selected_date
    exp_qs = Expense.objects.filter(
        created_by=request.user,
        expense_date=selected_date
    ).select_related("category")

    # Build unified entries list
    all_entries = []

    for p in pay_qs:
        # Determine classification
        m_raw = (p.method or "online").strip().lower()
        if m_raw in ("cash",):
            channel = "cash"
        elif m_raw in ("bank", "bank_transfer", "cheque", "rtgs", "neft"):
            channel = "bank"
        else:
            channel = "online"

        p_name = p.invoice.order.party.name if (p.invoice and p.invoice.order and p.invoice.order.party) else "Direct Customer"
        p_id = p.invoice.order.party.id if (p.invoice and p.invoice.order and p.invoice.order.party) else None
        inv_num = p.invoice.number if p.invoice else ""

        all_entries.append({
            "source": "payment",
            "id": p.id,
            "created_at": p.created_at,
            "party_id": p_id,
            "party_name": p_name,
            "type": "receipt",
            "type_label": "Receipt (Income)",
            "channel": channel,
            "mode": p.method or "Online",
            "reference": p.reference or inv_num or f"PAY-{p.id}",
            "notes": p.note or (f"Payment for Inv #{inv_num}" if inv_num else "Customer Receipt"),
            "amount": Decimal(str(p.amount or 0)),
        })

    for t in txn_qs:
        m_raw = (t.txn_mode or "cash").strip().lower()
        if m_raw in ("cash",):
            channel = "cash"
        elif m_raw in ("bank", "cheque"):
            channel = "bank"
        else:
            channel = "online"

        is_receipt = (t.txn_type == "credit")
        all_entries.append({
            "source": "transaction",
            "id": t.id,
            "created_at": t.created_at,
            "party_id": t.party.id if t.party else None,
            "party_name": t.party.name if t.party else "General Party",
            "type": "receipt" if is_receipt else "payment",
            "type_label": "Receipt (Income)" if is_receipt else "Payment (Outflow)",
            "channel": channel,
            "mode": t.txn_mode or "Cash",
            "reference": t.receipt or f"TXN-{t.id}",
            "notes": t.notes or ("Khata Inflow" if is_receipt else "Khata Outflow"),
            "amount": Decimal(str(t.amount or 0)),
        })

    for e in exp_qs:
        m_raw = (e.payment_mode or "cash").strip().lower()
        if m_raw in ("cash",):
            channel = "cash"
        elif m_raw in ("bank", "cheque", "netbanking"):
            channel = "bank"
        else:
            channel = "online"

        all_entries.append({
            "source": "expense",
            "id": e.id,
            "created_at": getattr(e, "created_at", None),
            "party_id": None,
            "party_name": e.vendor_name or (e.category.name if e.category else "General Expense"),
            "type": "expense",
            "type_label": "Expense (Outflow)",
            "channel": channel,
            "mode": e.payment_mode or "Cash",
            "reference": e.expense_number or f"EXP-{e.id}",
            "notes": e.description or (e.category.name if e.category else "Business Expense"),
            "amount": Decimal(str(e.amount_paid or 0)),
        })

    # Sort entries newest first
    all_entries.sort(key=lambda x: str(x.get("created_at") or ""), reverse=True)

    # Calculate Master KPI totals for selected date (across all entries)
    total_received_today = Decimal("0.00")
    cash_received_today = Decimal("0.00")
    online_received_today = Decimal("0.00")
    bank_received_today = Decimal("0.00")

    total_payments_today = Decimal("0.00")
    cash_paid_today = Decimal("0.00")
    online_paid_today = Decimal("0.00")
    bank_paid_today = Decimal("0.00")

    # Payment modes breakdown dict
    modes_breakdown = {
        "Cash": {"receipts": Decimal("0.00"), "payments": Decimal("0.00")},
        "UPI": {"receipts": Decimal("0.00"), "payments": Decimal("0.00")},
        "Bank Transfer / Cheque": {"receipts": Decimal("0.00"), "payments": Decimal("0.00")},
        "Card": {"receipts": Decimal("0.00"), "payments": Decimal("0.00")},
        "Online / Gateway / Wallet": {"receipts": Decimal("0.00"), "payments": Decimal("0.00")},
    }

    for item in all_entries:
        amt = item["amount"]
        m_norm = (item["mode"] or "").strip().lower()

        if item["type"] == "receipt":
            total_received_today += amt
            if item["channel"] == "cash":
                cash_received_today += amt
            elif item["channel"] == "bank":
                bank_received_today += amt
            else:
                online_received_today += amt

            if "cash" in m_norm:
                modes_breakdown["Cash"]["receipts"] += amt
            elif "upi" in m_norm:
                modes_breakdown["UPI"]["receipts"] += amt
            elif any(k in m_norm for k in ("bank", "cheque", "rtgs", "neft")):
                modes_breakdown["Bank Transfer / Cheque"]["receipts"] += amt
            elif "card" in m_norm:
                modes_breakdown["Card"]["receipts"] += amt
            else:
                modes_breakdown["Online / Gateway / Wallet"]["receipts"] += amt

        else:  # payment or expense
            total_payments_today += amt
            if item["channel"] == "cash":
                cash_paid_today += amt
            elif item["channel"] == "bank":
                bank_paid_today += amt
            else:
                online_paid_today += amt

            if "cash" in m_norm:
                modes_breakdown["Cash"]["payments"] += amt
            elif "upi" in m_norm:
                modes_breakdown["UPI"]["payments"] += amt
            elif any(k in m_norm for k in ("bank", "cheque", "rtgs", "neft")):
                modes_breakdown["Bank Transfer / Cheque"]["payments"] += amt
            elif "card" in m_norm:
                modes_breakdown["Card"]["payments"] += amt
            else:
                modes_breakdown["Online / Gateway / Wallet"]["payments"] += amt

    net_movement = total_received_today - total_payments_today

    # Party-wise billing, paid & bakaya summary
    parties_qs = Party.objects.filter(owner=request.user).order_by("name")
    party_summary_list = []
    total_receivable_bakaya = Decimal("0.00")

    for party in parties_qs:
        p_invoices = Invoice.objects.filter(order__party=party, order__owner=request.user)
        p_payments = Payment.objects.filter(invoice__order__party=party, invoice__order__owner=request.user, is_deleted=False)
        billing = sum((i.amount for i in p_invoices), Decimal("0.00"))
        paid = sum((p.amount for p in p_payments), Decimal("0.00"))
        bakaya = billing - paid
        if bakaya > 0:
            total_receivable_bakaya += bakaya

        if billing > 0 or paid > 0:
            party_summary_list.append({
                "party": party,
                "billing": billing,
                "paid": paid,
                "bakaya": bakaya if bakaya > Decimal("0.00") else Decimal("0.00"),
                "status": "Cleared" if bakaya <= Decimal("0.00") else ("Partial" if paid > 0 else "Unpaid"),
            })

    # Apply table filters (party, mode, search query) to displayed transactions
    filtered_entries = all_entries
    if selected_party_id and selected_party_id.isdigit():
        filtered_entries = [e for e in filtered_entries if e["party_id"] == int(selected_party_id)]
    if selected_mode:
        if selected_mode in ("cash", "bank", "online"):
            filtered_entries = [e for e in filtered_entries if e["channel"] == selected_mode]
        else:
            filtered_entries = [e for e in filtered_entries if selected_mode in (e["mode"] or "").lower()]
    if search_query:
        sq = search_query.lower()
        filtered_entries = [
            e for e in filtered_entries
            if sq in (e["party_name"] or "").lower()
            or sq in (e["reference"] or "").lower()
            or sq in (e["notes"] or "").lower()
            or sq in str(e["amount"])
        ]

    # Calculate running balance for filtered entries (ordered chronologically ascending then displayed)
    running_entries = list(reversed(filtered_entries))
    running_bal = Decimal("0.00")
    for item in running_entries:
        if item["type"] == "receipt":
            running_bal += item["amount"]
        else:
            running_bal -= item["amount"]
        item["running_balance"] = running_bal

    context = {
        "is_feature_enabled": is_feature_enabled,
        "selected_date": selected_date,
        "selected_party_id": selected_party_id,
        "selected_mode": selected_mode,
        "search_query": search_query,
        "parties": parties_qs,
        "entries": filtered_entries,
        "total_received_today": total_received_today,
        "cash_received_today": cash_received_today,
        "online_received_today": online_received_today,
        "bank_received_today": bank_received_today,
        "total_payments_today": total_payments_today,
        "cash_paid_today": cash_paid_today,
        "online_paid_today": online_paid_today,
        "bank_paid_today": bank_paid_today,
        "net_movement": net_movement,
        "total_receivable_bakaya": total_receivable_bakaya,
        "modes_breakdown": modes_breakdown,
        "party_summary_list": party_summary_list,
    }
    return render(request, "reports/roj_namcha.html", context)


@login_required
def bank_book_view(request):
    """
    Bank Book — Account-wise bank transaction register.
    Allows filtering by bank account, date range, and displays opening balance,
    deposits, withdrawals, and closing balances.
    """
    date_from, date_to = _date_range(request)
    account_id_raw = (request.GET.get("account_id") or "").strip()
    search_query = (request.GET.get("q") or "").strip()

    # Discover all Bank ledger accounts for this user (including dedicated bank subaccounts e.g. 1010-HDFC, 1020-KOTAK)
    bank_accounts = LedgerAccount.objects.filter(
        owner=request.user
    ).filter(
        Q(code="BANK") | Q(code__startswith="1010-") | Q(code__startswith="1020-") | Q(connected_bank_accounts__isnull=False)
    ).distinct().order_by("code")

    selected_account = None
    if account_id_raw and account_id_raw.isdigit():
        selected_account = bank_accounts.filter(id=int(account_id_raw)).first()

    if not selected_account and bank_accounts.exists():
        selected_account = bank_accounts.first()

    entries = []
    opening_balance = Decimal("0.00")
    total_deposits = Decimal("0.00")
    total_withdrawals = Decimal("0.00")
    closing_balance = Decimal("0.00")

    if selected_account:
        from ledger.models import LedgerEntry
        base_qs = LedgerEntry.objects.filter(
            transaction__owner=request.user,
            account=selected_account
        ).select_related("transaction", "party")

        # Opening balance before date_from
        if date_from:
            prior_agg = base_qs.filter(transaction__date__lt=date_from).aggregate(
                total_dr=Sum("debit"),
                total_cr=Sum("credit")
            )
            dr_prior = prior_agg["total_dr"] or Decimal("0.00")
            cr_prior = prior_agg["total_cr"] or Decimal("0.00")
            opening_balance = dr_prior - cr_prior

        curr_qs = base_qs
        if date_from:
            curr_qs = curr_qs.filter(transaction__date__gte=date_from)
        if date_to:
            curr_qs = curr_qs.filter(transaction__date__lte=date_to)
        if search_query:
            curr_qs = curr_qs.filter(
                Q(transaction__reference_no__icontains=search_query)
                | Q(transaction__narration__icontains=search_query)
                | Q(party__name__icontains=search_query)
                | Q(description__icontains=search_query)
            )

        curr_qs = curr_qs.order_by("transaction__date", "transaction_id", "line_no", "id")

        running = opening_balance
        for le in curr_qs:
            dr = le.debit or Decimal("0.00")
            cr = le.credit or Decimal("0.00")
            running += (dr - cr)
            total_deposits += dr
            total_withdrawals += cr

            entries.append({
                "id": le.id,
                "transaction_id": le.transaction.id,
                "party_id": le.party.id if le.party else None,
                "date": le.transaction.date,
                "voucher_type": le.transaction.voucher_type,
                "reference_no": le.transaction.reference_no,
                "party": le.party.name if le.party else (le.transaction.narration or "Bank Transaction"),
                "narration": le.transaction.narration or le.description or "",
                "deposit": dr,
                "withdrawal": cr,
                "balance": running,
            })

        closing_balance = running
    else:
        # Fallback if no specific LedgerAccount is found, check payment transactions with bank mode
        opening_balance = Decimal("0.00")
        closing_balance = Decimal("0.00")

    context = {
        "bank_accounts": bank_accounts,
        "selected_account": selected_account,
        "date_from": date_from,
        "date_to": date_to,
        "search_query": search_query,
        "entries": entries,
        "opening_balance": opening_balance,
        "total_deposits": total_deposits,
        "total_withdrawals": total_withdrawals,
        "closing_balance": closing_balance,
    }
    return render(request, "reports/bank_book.html", context)


@login_required
def receipt_report(request):
    """
    Receipt Report — Details all actual money received from customers across
    all payment channels (Cash, UPI, Bank Transfer, Card, Wallet) against invoices.
    """
    date_from, date_to = _date_range(request)
    selected_party_id = (request.GET.get("party") or "").strip()
    selected_mode = (request.GET.get("mode") or "").strip().lower()
    selected_status = (request.GET.get("status") or "").strip().lower()
    search_query = (request.GET.get("q") or "").strip()

    parties = Party.objects.filter(owner=request.user).order_by("name")

    payments_qs = Payment.objects.filter(
        invoice__order__owner=request.user,
        is_deleted=False
    ).select_related("invoice__order__party", "invoice__order")

    if date_from:
        payments_qs = payments_qs.filter(created_at__date__gte=date_from)
    if date_to:
        payments_qs = payments_qs.filter(created_at__date__lte=date_to)
    if selected_party_id and selected_party_id.isdigit():
        payments_qs = payments_qs.filter(invoice__order__party_id=int(selected_party_id))
    if selected_mode:
        payments_qs = payments_qs.filter(method__iexact=selected_mode)
    if search_query:
        payments_qs = payments_qs.filter(
            Q(reference__icontains=search_query)
            | Q(note__icontains=search_query)
            | Q(invoice__number__icontains=search_query)
            | Q(invoice__order__party__name__icontains=search_query)
        )

    payments_qs = payments_qs.order_by("-created_at")

    # Metrics calculation
    total_receipts_amount = Decimal("0.00")
    cash_receipts = Decimal("0.00")
    upi_receipts = Decimal("0.00")
    bank_receipts = Decimal("0.00")
    card_receipts = Decimal("0.00")
    other_receipts = Decimal("0.00")

    receipts_list = []
    for p in payments_qs:
        amt = Decimal(str(p.amount or 0))
        total_receipts_amount += amt
        m_lower = (p.method or "").lower()

        if "cash" in m_lower:
            cash_receipts += amt
            badge_class = "bg-success-subtle text-success border border-success"
        elif "upi" in m_lower:
            upi_receipts += amt
            badge_class = "bg-primary-subtle text-primary border border-primary"
        elif any(k in m_lower for k in ("bank", "cheque", "rtgs", "neft")):
            bank_receipts += amt
            badge_class = "bg-info-subtle text-info border border-info"
        elif "card" in m_lower:
            card_receipts += amt
            badge_class = "bg-warning-subtle text-warning-emphasis border border-warning"
        else:
            other_receipts += amt
            badge_class = "bg-secondary-subtle text-secondary border border-secondary"

        inv = p.invoice
        inv_amt = Decimal(str(inv.amount or 0)) if inv else Decimal("0.00")
        total_inv_paid = sum((pm.amount for pm in inv.payments.filter(is_deleted=False)), Decimal("0.00")) if inv else amt

        # Categorize settlement: Full, Partial, Advance
        if total_inv_paid >= inv_amt and inv_amt > 0:
            settlement_status = "Full"
            settlement_badge = "bg-success"
        elif total_inv_paid > 0 and total_inv_paid < inv_amt:
            settlement_status = "Partial"
            settlement_badge = "bg-warning text-dark"
        elif total_inv_paid > inv_amt:
            settlement_status = "Advance / Overpaid"
            settlement_badge = "bg-info"
        else:
            settlement_status = "Received"
            settlement_badge = "bg-primary"

        receipts_list.append({
            "payment": p,
            "receipt_number": p.reference or f"RCP-{p.id:05d}",
            "party": inv.order.party if (inv and inv.order and inv.order.party) else None,
            "invoice_number": inv.number if inv else "-",
            "invoice_amount": inv_amt,
            "amount": amt,
            "method": p.method or "Online",
            "badge_class": badge_class,
            "settlement_status": settlement_status,
            "settlement_badge": settlement_badge,
            "date": p.created_at,
            "note": p.note or "",
        })

    # Available distinct modes for dropdown
    available_modes = ["cash", "upi", "card", "bank", "wallet", "online"]

    context = {
        "receipts": receipts_list,
        "parties": parties,
        "available_modes": available_modes,
        "date_from": date_from,
        "date_to": date_to,
        "selected_party_id": selected_party_id,
        "selected_mode": selected_mode,
        "selected_status": selected_status,
        "search_query": search_query,
        "total_receipts_amount": total_receipts_amount,
        "total_count": len(receipts_list),
        "cash_receipts": cash_receipts,
        "upi_receipts": upi_receipts,
        "bank_receipts": bank_receipts,
        "card_receipts": card_receipts,
        "other_receipts": other_receipts,
    }
    return render(request, "reports/receipt_report.html", context)


# ==============================================================================
# STEP 55: SCHEDULED RECONCILIATION & REPORT DELIVERY CONTROLLERS
# ==============================================================================

@login_required
def scheduled_delivery_list_view(request):
    """
    Lists all scheduled reconciliation and report delivery configurations for user.
    """
    from reports.models import ScheduledReportDelivery, ScheduledDeliveryLog
    schedules = ScheduledReportDelivery.objects.filter(owner=request.user).order_by("-created_at")
    recent_logs = ScheduledDeliveryLog.objects.filter(schedule__owner=request.user).order_by("-executed_at")[:10]

    context = {
        "schedules": schedules,
        "recent_logs": recent_logs,
    }
    return render(request, "reports/scheduled_delivery_list.html", context)


@login_required
def scheduled_delivery_create_view(request):
    """
    Creates a new user-controlled scheduled reconciliation and report delivery rule.
    Default status is strictly OFF (is_active=False) until explicitly enabled.
    """
    from reports.models import ScheduledReportDelivery

    if request.method == "POST":
        name = (request.POST.get("name") or "Executive Financial Reconciliation").strip()
        frequency = request.POST.get("frequency") or ScheduledReportDelivery.Frequency.DAILY
        execution_time = request.POST.get("execution_time") or "08:00:00"
        timezone_name = request.POST.get("timezone_name") or "Asia/Kolkata"
        channel = request.POST.get("channel") or ScheduledReportDelivery.Channel.EMAIL
        recipient_emails = (request.POST.get("recipient_emails") or "").strip()
        recipient_whatsapps = (request.POST.get("recipient_whatsapps") or "").strip()

        is_active = (request.POST.get("is_active") == "on")
        attach_pdf = (request.POST.get("attach_pdf") == "on")
        attach_excel = (request.POST.get("attach_excel") == "on")
        require_zero_variance = (request.POST.get("require_zero_variance") == "on")

        schedule = ScheduledReportDelivery.objects.create(
            owner=request.user,
            name=name,
            frequency=frequency,
            execution_time=execution_time,
            timezone_name=timezone_name,
            channel=channel,
            recipient_emails=recipient_emails,
            recipient_whatsapps=recipient_whatsapps,
            is_active=is_active,
            attach_pdf=attach_pdf,
            attach_excel=attach_excel,
            require_zero_variance=require_zero_variance,
        )
        messages.success(request, f"Schedule '{schedule.name}' successfully configured (Status: {'Active' if is_active else 'Disabled'}).")
        return redirect("reports:scheduled_delivery_list")

    return render(request, "reports/scheduled_delivery_form.html", {
        "is_create": True,
        "frequencies": ScheduledReportDelivery.Frequency.choices,
        "channels": ScheduledReportDelivery.Channel.choices,
    })


@login_required
def scheduled_delivery_edit_view(request, schedule_id: int):
    """
    Edits an existing scheduled delivery rule with tenant safety.
    """
    from reports.models import ScheduledReportDelivery
    schedule = get_object_or_404(ScheduledReportDelivery, id=schedule_id, owner=request.user)

    if request.method == "POST":
        schedule.name = (request.POST.get("name") or schedule.name).strip()
        schedule.frequency = request.POST.get("frequency") or schedule.frequency
        schedule.execution_time = request.POST.get("execution_time") or schedule.execution_time
        schedule.timezone_name = request.POST.get("timezone_name") or schedule.timezone_name
        schedule.channel = request.POST.get("channel") or schedule.channel
        schedule.recipient_emails = (request.POST.get("recipient_emails") or "").strip()
        schedule.recipient_whatsapps = (request.POST.get("recipient_whatsapps") or "").strip()

        schedule.is_active = (request.POST.get("is_active") == "on")
        schedule.attach_pdf = (request.POST.get("attach_pdf") == "on")
        schedule.attach_excel = (request.POST.get("attach_excel") == "on")
        schedule.require_zero_variance = (request.POST.get("require_zero_variance") == "on")

        schedule.save()
        messages.success(request, f"Schedule '{schedule.name}' updated successfully.")
        return redirect("reports:scheduled_delivery_list")

    return render(request, "reports/scheduled_delivery_form.html", {
        "schedule": schedule,
        "is_create": False,
        "frequencies": ScheduledReportDelivery.Frequency.choices,
        "channels": ScheduledReportDelivery.Channel.choices,
    })


@login_required
def scheduled_delivery_toggle_view(request, schedule_id: int):
    """
    Toggles schedule between Active and Paused.
    Enforces policy precedence: Non-admin users cannot deactivate mandatory schedules.
    """
    from reports.models import ScheduledReportDelivery
    schedule = get_object_or_404(ScheduledReportDelivery, id=schedule_id, owner=request.user)

    if schedule.policy_mode == ScheduledReportDelivery.PolicyMode.MANDATORY and schedule.is_active:
        if not (request.user.is_staff or request.user.is_superuser):
            messages.error(request, "This schedule is enforced by company administrative policy. You cannot disable mandatory reconciliation.")
            return redirect("reports:scheduled_delivery_list")

    schedule.is_active = not schedule.is_active
    schedule.save(update_fields=["is_active", "updated_at"])
    state_str = "activated" if schedule.is_active else "paused"
    messages.info(request, f"Schedule '{schedule.name}' is now {state_str}.")
    return redirect("reports:scheduled_delivery_list")


@login_required
def scheduled_delivery_delete_view(request, schedule_id: int):
    """
    Deletes schedule safely.
    """
    from reports.models import ScheduledReportDelivery
    schedule = get_object_or_404(ScheduledReportDelivery, id=schedule_id, owner=request.user)
    name = schedule.name
    schedule.delete()
    messages.warning(request, f"Schedule '{name}' was deleted.")
    return redirect("reports:scheduled_delivery_list")


@login_required
def scheduled_delivery_execute_now_view(request, schedule_id: int):
    """
    Executes immediate reconciliation and multichannel delivery run for authorized user.
    """
    from reports.models import ScheduledReportDelivery
    from reports.services.scheduled_delivery_service import execute_single_delivery_schedule

    schedule = get_object_or_404(ScheduledReportDelivery, id=schedule_id, owner=request.user)
    log = execute_single_delivery_schedule(schedule.id, force=True)

    if log.status == "success":
        messages.success(request, f"Reconciliation and delivery completed successfully for '{schedule.name}'.")
    elif log.status == "failed_reconciliation":
        messages.error(request, f"Reconciliation blocked due to accounting discrepancy: {log.error_details}")
    else:
        messages.warning(request, f"Executed with notice: {log.error_details or log.status}")

    return redirect("reports:scheduled_delivery_logs")


@login_required
def scheduled_delivery_logs_view(request):
    """
    Displays full audit history of reconciliation runs and deliveries.
    """
    from reports.models import ScheduledDeliveryLog
    logs = ScheduledDeliveryLog.objects.filter(schedule__owner=request.user).select_related("schedule").order_by("-executed_at")[:50]
    return render(request, "reports/scheduled_delivery_logs.html", {"logs": logs})


@login_required
def scheduled_delivery_detail_view(request, schedule_id: int):
    """
    Step 71: Schedule Detail, Multi-Recipient Inspection & Execution History.
    """
    from reports.models import ScheduledReportDelivery, ScheduledDeliveryLog
    schedule = get_object_or_404(ScheduledReportDelivery, id=schedule_id, owner=request.user)
    recent_logs = ScheduledDeliveryLog.objects.filter(schedule=schedule).order_by("-executed_at")[:20]

    return render(request, "reports/scheduled_delivery_detail.html", {
        "schedule": schedule,
        "recent_logs": recent_logs,
    })


@login_required
def financial_report_catalog_view(request):
    """
    Step 71: Complete 20-Report Financial Catalog and Scheduling Registry.
    Lists all supported statutory and management reports with direct links to preview and schedule.
    """
    reports_catalog = [
        {"id": "day_book", "name": "Day Book", "category": "Core Accounting", "format": "PDF / Excel", "desc": "Chronological journal of all ledger entries for the day."},
        {"id": "roj_namcha", "name": "Roj Namcha", "category": "Core Accounting", "format": "PDF / Excel", "desc": "Traditional Indian daily cash-cum-journal register."},
        {"id": "cash_book", "name": "Cash Book", "category": "Core Accounting", "format": "PDF / Excel", "desc": "Receipts and disbursements from physical cash drawers."},
        {"id": "bank_book", "name": "Bank Book", "category": "Banking", "format": "PDF / Excel", "desc": "General Ledger bank transactions and running bank balances."},
        {"id": "receipt_report", "name": "Receipt Report", "category": "Receivables", "format": "PDF / Excel", "desc": "Customer collections, payment modes, and invoice allocations."},
        {"id": "payment_report", "name": "Payment Report", "category": "Disbursements", "format": "PDF / Excel", "desc": "Vendor payouts, expense vouchers, and bank transfers."},
        {"id": "brs", "name": "Bank Reconciliation Statement (BRS)", "category": "Banking", "format": "PDF / Excel", "desc": "Mathematical reconciliation between Bank Statement and Cash Book."},
        {"id": "trial_balance", "name": "Trial Balance", "category": "Statutory Financials", "format": "PDF / Excel", "desc": "Debit-credit equality across all 9 General Ledger accounts."},
        {"id": "profit_loss", "name": "Profit and Loss Statement", "category": "Statutory Financials", "format": "PDF / Excel", "desc": "Operating revenues, COGS, gross margin, and net profit."},
        {"id": "balance_sheet", "name": "Balance Sheet", "category": "Statutory Financials", "format": "PDF / Excel", "desc": "Assets, liabilities, owner equity, and retained earnings."},
        {"id": "sales_report", "name": "Sales Register", "category": "Commerce", "format": "PDF / Excel", "desc": "Summary and detailed invoice line items and tax splits."},
        {"id": "purchase_report", "name": "Purchase Register", "category": "Commerce", "format": "PDF / Excel", "desc": "Vendor purchase invoices, inventory receipts, and input tax."},
        {"id": "sales_outstanding", "name": "Sales Outstanding (Bakaya)", "category": "Receivables", "format": "PDF / Excel", "desc": "Customer aging analysis and overdue payment reminders."},
        {"id": "purchase_outstanding", "name": "Purchase Outstanding", "category": "Payables", "format": "PDF / Excel", "desc": "Pending supplier bills and vendor payment schedules."},
        {"id": "party_ledger", "name": "Party Ledger Statement", "category": "Parties & CRM", "format": "PDF / Excel", "desc": "Account statement of specific customers or suppliers."},
        {"id": "expense_report", "name": "Operating Expense Report", "category": "Expenses", "format": "PDF / Excel", "desc": "Categorized operational costs and vendor expense vouchers."},
        {"id": "stock_report", "name": "Inventory & Stock Valuation", "category": "Inventory", "format": "PDF / Excel", "desc": "Current product stock quantities, reorder levels, and valuation."},
        {"id": "gst_reports", "name": "GST Statutory Returns (GSTR-1 / GSTR-3B)", "category": "Taxation", "format": "JSON / Excel", "desc": "B2B, B2C taxable invoices, HSN summaries, and tax liabilities."},
        {"id": "gateway_settlement", "name": "Payment Gateway Settlement Report", "category": "Gateway & Online", "format": "Excel", "desc": "Razorpay, PhonePe, Paytm, PayU, Cashfree batch payouts."},
        {"id": "wallet_report", "name": "Central Wallet Audit Report", "category": "Wallet & Billing", "format": "Excel", "desc": "User wallet credits, WhatsApp/SMS service charges, and balances."},
    ]

    return render(request, "reports/financial_report_catalog.html", {
        "catalog": reports_catalog,
    })



# ==============================================================================
# STEP 55: ENTERPRISE RECONCILIATION DASHBOARD, WIZARD, EXCEPTIONS & APPROVALS
# ==============================================================================

@login_required
def scheduled_reconciliation_dashboard_view(request):
    """
    Step 55 Global Intelligent Reconciliation & Smart Scheduler Dashboard.
    Provides horizontal metric cards, reconciliation status, exceptions, and quick actions.
    """
    from reports.models import ScheduledReportDelivery, ScheduledDeliveryLog, ReconciliationException, ReconciliationApproval
    from reports.services.scheduled_delivery_service import perform_full_accounting_reconciliation

    # Fetch user schedules
    schedules = ScheduledReportDelivery.objects.filter(owner=request.user).order_by("-is_active", "-created_at")
    total_schedules = schedules.count()
    active_schedules = schedules.filter(is_active=True).count()
    mandatory_schedules = schedules.filter(policy_mode=ScheduledReportDelivery.PolicyMode.MANDATORY).count()

    # Fetch logs & statistics
    logs = ScheduledDeliveryLog.objects.filter(schedule__owner=request.user).select_related("schedule").order_by("-executed_at")
    total_runs = logs.count()
    successful_runs = logs.filter(status=ScheduledDeliveryLog.Status.SUCCESS).count()
    reconciled_runs = logs.filter(is_reconciled=True).count()
    zero_variance_rate = round((reconciled_runs / total_runs * 100), 1) if total_runs > 0 else 100.0

    # Exceptions & Approvals
    exceptions_qs = ReconciliationException.objects.filter(schedule__owner=request.user)
    open_exceptions_count = exceptions_qs.filter(status__in=[ReconciliationException.Status.OPEN, ReconciliationException.Status.IN_REVIEW]).count()
    critical_exceptions_count = exceptions_qs.filter(severity=ReconciliationException.Severity.CRITICAL, status=ReconciliationException.Status.OPEN).count()

    approvals_qs = ReconciliationApproval.objects.filter(schedule__owner=request.user)
    pending_approvals_count = approvals_qs.filter(status=ReconciliationApproval.Status.PENDING).count()

    # Run on-demand live reconciliation preview metrics
    live_metrics = perform_full_accounting_reconciliation(request.user)

    context = {
        "schedules": schedules[:10],
        "total_schedules": total_schedules,
        "active_schedules": active_schedules,
        "mandatory_schedules": mandatory_schedules,
        "total_runs": total_runs,
        "successful_runs": successful_runs,
        "zero_variance_rate": zero_variance_rate,
        "open_exceptions_count": open_exceptions_count,
        "critical_exceptions_count": critical_exceptions_count,
        "pending_approvals_count": pending_approvals_count,
        "recent_logs": logs[:8],
        "recent_exceptions": exceptions_qs.order_by("-created_at")[:5],
        "live_metrics": live_metrics,
        "is_admin": request.user.is_staff or request.user.is_superuser,
    }
    return render(request, "reports/scheduled_reconciliation_dashboard.html", context)


@login_required
def scheduled_setup_wizard_view(request):
    """
    Step 55 Smart Setup Wizard (Steps 1–9) with Basic, Advanced, and Enterprise Presets.
    """
    from reports.models import ScheduledReportDelivery

    if request.method == "POST":
        preset = request.POST.get("preset_type", ScheduledReportDelivery.PresetType.BASIC)
        name = (request.POST.get("name") or f"Executive {preset.title()} Reconciliation").strip()
        frequency = request.POST.get("frequency", ScheduledReportDelivery.Frequency.DAILY)
        execution_time = request.POST.get("execution_time", "08:00:00")
        timezone_name = request.POST.get("timezone_name", "Asia/Kolkata")
        channel = request.POST.get("channel", ScheduledReportDelivery.Channel.BOTH)

        recipient_emails = (request.POST.get("recipient_emails") or "").strip()
        recipient_whatsapps = (request.POST.get("recipient_whatsapps") or "").strip()
        recipient_sms = (request.POST.get("recipient_sms") or "").strip()

        # Policy & Role enforcement
        policy_mode = request.POST.get("policy_mode", ScheduledReportDelivery.PolicyMode.OPTIONAL)
        if policy_mode == ScheduledReportDelivery.PolicyMode.MANDATORY and not (request.user.is_staff or request.user.is_superuser):
            policy_mode = ScheduledReportDelivery.PolicyMode.OPTIONAL

        enforced_roles = (request.POST.get("enforced_roles") or "").strip()

        # Checkboxes
        is_active = (request.POST.get("is_active") == "on")
        attach_pdf = (request.POST.get("attach_pdf") == "on")
        attach_excel = (request.POST.get("attach_excel") == "on")
        require_zero_variance = (request.POST.get("require_zero_variance") == "on")

        schedule = ScheduledReportDelivery.objects.create(
            owner=request.user,
            name=name,
            preset_type=preset,
            frequency=frequency,
            execution_time=execution_time,
            timezone_name=timezone_name,
            channel=channel,
            policy_mode=policy_mode,
            enforced_roles=enforced_roles,
            mandatory_enforced_by=request.user if policy_mode == ScheduledReportDelivery.PolicyMode.MANDATORY else None,
            recipient_emails=recipient_emails,
            recipient_whatsapps=recipient_whatsapps,
            recipient_sms=recipient_sms,
            is_active=is_active,
            attach_pdf=attach_pdf,
            attach_excel=attach_excel,
            require_zero_variance=require_zero_variance,
        )
        messages.success(request, f"Smart Reconciliation Schedule '{schedule.name}' configured via {preset.title()} Wizard!")
        return redirect("reports:scheduled_reconciliation_dashboard")

    return render(request, "reports/scheduled_setup_wizard.html", {
        "frequencies": ScheduledReportDelivery.Frequency.choices,
        "channels": ScheduledReportDelivery.Channel.choices,
        "policy_modes": ScheduledReportDelivery.PolicyMode.choices,
        "presets": ScheduledReportDelivery.PresetType.choices,
        "is_admin": request.user.is_staff or request.user.is_superuser,
    })


@login_required
def reconciliation_exception_center_view(request):
    """
    Step 55 Exception Center: Lists variances, discrepancies, and unallocated items.
    Allows assigning, annotating, and resolving reconciliation exceptions.
    """
    from reports.models import ReconciliationException

    exceptions = ReconciliationException.objects.filter(schedule__owner=request.user).select_related("schedule", "assigned_to")

    status_filter = request.GET.get("status")
    severity_filter = request.GET.get("severity")

    if status_filter:
        exceptions = exceptions.filter(status=status_filter)
    if severity_filter:
        exceptions = exceptions.filter(severity=severity_filter)

    return render(request, "reports/reconciliation_exception_center.html", {
        "exceptions": exceptions,
        "status_choices": ReconciliationException.Status.choices,
        "severity_choices": ReconciliationException.Severity.choices,
        "current_status": status_filter,
        "current_severity": severity_filter,
    })


@login_required
def reconciliation_exception_resolve_view(request, exception_id: int):
    """
    Resolves or updates an exception record with notes.
    """
    from reports.models import ReconciliationException
    exc = get_object_or_404(ReconciliationException, id=exception_id, schedule__owner=request.user)

    if request.method == "POST":
        action = request.POST.get("action", "resolve")
        notes = request.POST.get("resolution_notes", "").strip()

        if action == "resolve":
            exc.status = ReconciliationException.Status.RESOLVED
            exc.resolution_notes = notes
            exc.resolved_by = request.user
            exc.resolved_at = timezone.now()
            messages.success(request, f"Exception #{exc.id} marked as Resolved.")
        elif action == "reject":
            exc.status = ReconciliationException.Status.REJECTED
            exc.resolution_notes = notes
            exc.resolved_by = request.user
            exc.resolved_at = timezone.now()
            messages.info(request, f"Exception #{exc.id} dismissed as False Positive.")
        elif action == "in_review":
            exc.status = ReconciliationException.Status.IN_REVIEW
            exc.resolution_notes = notes
            messages.info(request, f"Exception #{exc.id} moved to In Review.")

        exc.save()
    return redirect("reports:reconciliation_exception_center")


@login_required
def reconciliation_approval_center_view(request):
    """
    Step 55 Approval Center: Management sign-off for exceptions and reconciliation overrides.
    """
    from reports.models import ReconciliationApproval
    approvals = ReconciliationApproval.objects.filter(schedule__owner=request.user).select_related("requested_by", "approver", "schedule")

    if request.method == "POST":
        approval_id = request.POST.get("approval_id")
        action = request.POST.get("action")
        notes = request.POST.get("approval_notes", "").strip()

        approval = get_object_or_404(ReconciliationApproval, id=approval_id, schedule__owner=request.user)
        if action == "approve":
            approval.status = ReconciliationApproval.Status.APPROVED
            approval.approver = request.user
            approval.approval_notes = notes
            approval.acted_at = timezone.now()
            messages.success(request, f"Approval Request #{approval.id} approved.")
        elif action == "reject":
            approval.status = ReconciliationApproval.Status.REJECTED
            approval.approver = request.user
            approval.approval_notes = notes
            approval.acted_at = timezone.now()
            messages.warning(request, f"Approval Request #{approval.id} rejected.")
        approval.save()
        return redirect("reports:reconciliation_approval_center")

    return render(request, "reports/reconciliation_approval_center.html", {
        "approvals": approvals,
        "is_admin": request.user.is_staff or request.user.is_superuser,
    })


@login_required
def admin_policy_settings_view(request):
    """
    Step 55 Company Admin Policy Settings: Enforce mandatory reporting and reconciliation rules.
    Ordinary users cannot disable mandatory schedules.
    """
    from reports.models import ScheduledReportDelivery

    if not (request.user.is_staff or request.user.is_superuser):
        messages.error(request, "Access restricted to Company Administrators.")
        return redirect("reports:scheduled_reconciliation_dashboard")

    mandatory_schedules = ScheduledReportDelivery.objects.filter(
        owner=request.user,
        policy_mode=ScheduledReportDelivery.PolicyMode.MANDATORY
    )

    return render(request, "reports/admin_policy_settings.html", {
        "mandatory_schedules": mandatory_schedules,
    })


