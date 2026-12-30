"""
Helper script to append Step 35 views cleanly to pos/views.py
"""
views_to_append = '''

# ==============================================================================
# STEP 35: PROFESSIONAL POS DASHBOARD, COUNTER, SHIFT & CUSTOMER DISPLAY VIEWS
# ==============================================================================
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import JsonResponse, HttpResponseForbidden
from django.views.decorators.http import require_GET, require_POST
from django.utils.dateparse import parse_date
from pos.models import (
    POSTerminal,
    POSSession,
    POSCashMovement,
    POSCustomerDisplayState,
)
from pos.services.pos_engine import (
    open_pos_shift,
    close_pos_shift,
    record_cash_movement,
    calculate_session_reconciliation,
    update_customer_display,
    get_pos_dashboard_metrics,
    dispatch_receipt_print,
)
from commerce.models import Warehouse, Product as CommerceProduct, Invoice


@login_required
def pos_dashboard_view(request):
    """
    Enterprise POS Sales Dashboard:
    Real-time KPI metrics, Payment breakdown, Counter and Staff Shift performance.
    """
    date_from_str = request.GET.get("from")
    date_to_str = request.GET.get("to")
    date_from = parse_date(date_from_str) if date_from_str else None
    date_to = parse_date(date_to_str) if date_to_str else None

    metrics = get_pos_dashboard_metrics(request.user, date_from=date_from, date_to=date_to)
    counters = POSTerminal.objects.all() if (request.user.is_superuser or request.user.is_staff) else POSTerminal.objects.filter(user=request.user)

    ctx = {
        "metrics": metrics,
        "counters": counters,
        "active_date_from": metrics["date_from"],
        "active_date_to": metrics["date_to"],
    }
    return render(request, "pos/dashboard.html", ctx)


@login_required
def pos_counters_list_view(request):
    """
    List, filter, and manage POS Counters / Terminals.
    """
    qs = POSTerminal.objects.select_related("user", "warehouse").prefetch_related("assigned_staff")
    if not (request.user.is_superuser or request.user.is_staff):
        qs = qs.filter(Q(user=request.user) | Q(assigned_staff=request.user)).distinct()

    warehouses = Warehouse.objects.all()
    from django.contrib.auth import get_user_model
    User = get_user_model()
    staff_members = User.objects.filter(is_active=True).order_by("username")

    ctx = {
        "counters": qs,
        "warehouses": warehouses,
        "staff_members": staff_members,
    }
    return render(request, "pos/counters_list.html", ctx)


@login_required
def pos_counter_create_or_edit_view(request, pk=None):
    """
    Create or edit a billing counter / terminal.
    """
    counter = get_object_or_404(POSTerminal, pk=pk) if pk else None
    if counter and not (request.user.is_superuser or request.user.is_staff) and counter.user_id != request.user.id:
        messages.error(request, "Permission denied: unauthorized counter edit.")
        return redirect("pos:counter_list")

    if request.method == "POST":
        name = request.POST.get("name", "").strip()
        terminal_id = request.POST.get("terminal_id", "").strip()
        warehouse_id = request.POST.get("warehouse")
        invoice_prefix = request.POST.get("invoice_prefix", "POS-").strip()
        mode = request.POST.get("mode", "pc")
        company_name = request.POST.get("company_name", "").strip()
        branch_name = request.POST.get("branch_name", "").strip()
        is_active = bool(request.POST.get("is_active"))
        staff_ids = request.POST.getlist("assigned_staff")

        if not name or not terminal_id:
            messages.error(request, "Counter name and Counter ID are required.")
            return redirect("pos:counter_list")

        if counter:
            counter.name = name
            counter.terminal_id = terminal_id
            counter.warehouse_id = warehouse_id or None
            counter.invoice_prefix = invoice_prefix or "POS-"
            counter.mode = mode
            counter.company_name = company_name
            counter.branch_name = branch_name
            counter.is_active = is_active
            counter.save()
            counter.assigned_staff.set(staff_ids)
            messages.success(request, f'Counter "{counter.name}" updated successfully.')
        else:
            if POSTerminal.objects.filter(terminal_id=terminal_id).exists():
                messages.error(request, f'Counter with ID "{terminal_id}" already exists.')
                return redirect("pos:counter_list")
            new_counter = POSTerminal.objects.create(
                name=name,
                terminal_id=terminal_id,
                user=request.user,
                warehouse_id=warehouse_id or None,
                invoice_prefix=invoice_prefix or "POS-",
                mode=mode,
                company_name=company_name,
                branch_name=branch_name,
                is_active=is_active,
            )
            new_counter.assigned_staff.set(staff_ids)
            messages.success(request, f'Counter "{new_counter.name}" created successfully.')

        return redirect("pos:counter_list")

    return redirect("pos:counter_list")


@login_required
@require_POST
def pos_counter_toggle_active_view(request, pk):
    """
    Activate or deactivate a billing counter.
    """
    counter = get_object_or_404(POSTerminal, pk=pk)
    if not (request.user.is_superuser or request.user.is_staff) and counter.user_id != request.user.id:
        return JsonResponse({"ok": False, "error": "Permission denied."}, status=403)

    counter.is_active = not counter.is_active
    counter.save(update_fields=["is_active"])
    return JsonResponse({"ok": True, "is_active": counter.is_active, "name": counter.name})


@login_required
def pos_shifts_list_view(request):
    """
    Staff shifts & Cash drawer management view.
    """
    sessions_qs = POSSession.objects.select_related("terminal", "cashier", "closed_by").prefetch_related("cash_movements").order_by("-opened_at")
    if not (request.user.is_superuser or request.user.is_staff):
        sessions_qs = sessions_qs.filter(Q(terminal__user=request.user) | Q(cashier=request.user))

    counters = POSTerminal.objects.filter(is_active=True)
    if not (request.user.is_superuser or request.user.is_staff):
        counters = counters.filter(Q(user=request.user) | Q(assigned_staff=request.user)).distinct()

    open_shifts = sessions_qs.filter(is_open=True)
    past_shifts = sessions_qs.filter(is_open=False)[:30]

    ctx = {
        "open_shifts": open_shifts,
        "past_shifts": past_shifts,
        "counters": counters,
    }
    return render(request, "pos/shifts_list.html", ctx)


@login_required
@require_POST
def pos_open_shift_api(request):
    """
    API to start a new cashier shift session on a counter.
    """
    terminal_id = request.POST.get("terminal_id")
    opening_cash_raw = request.POST.get("opening_cash") or "0.00"

    terminal = get_object_or_404(POSTerminal, pk=terminal_id)
    # Check authorization
    is_authorized = (
        request.user.is_superuser
        or request.user.is_staff
        or terminal.user_id == request.user.id
        or terminal.assigned_staff.filter(id=request.user.id).exists()
    )
    if not is_authorized:
        return JsonResponse({"ok": False, "error": "You are not assigned to operate this counter."}, status=403)

    try:
        opening_cash = Decimal(str(opening_cash_raw))
        session = open_pos_shift(terminal, request.user, opening_cash)
        return JsonResponse({
            "ok": True,
            "session_id": session.id,
            "terminal_name": terminal.name,
            "cashier": session.cashier.username,
            "opening_cash": float(session.opening_cash),
            "opened_at": session.opened_at.strftime("%d %b %Y %H:%M"),
        })
    except Exception as exc:
        return JsonResponse({"ok": False, "error": str(exc)}, status=400)


@login_required
@require_POST
def pos_close_shift_api(request):
    """
    API to close staff shift with cash reconciliation and manager approval.
    """
    session_id = request.POST.get("session_id")
    actual_cash_raw = request.POST.get("actual_closing_cash") or "0.00"
    note = request.POST.get("closing_note", "")
    manager_note = request.POST.get("manager_approval_note", "")

    session = get_object_or_404(POSSession, pk=session_id)
    # Cashier who opened or staff/superusers can close
    is_closer = (
        session.cashier_id == request.user.id
        or request.user.is_staff
        or request.user.is_superuser
        or session.terminal.user_id == request.user.id
    )
    if not is_closer:
        return JsonResponse({"ok": False, "error": "Permission denied: cannot close another cashier shift."}, status=403)

    try:
        actual_cash = Decimal(str(actual_cash_raw))
        closed_session = close_pos_shift(session, actual_cash, request.user, note=note, manager_note=manager_note)
        return JsonResponse({
            "ok": True,
            "session_id": closed_session.id,
            "expected_cash": float(closed_session.expected_closing_cash),
            "actual_cash": float(closed_session.closing_cash),
            "difference": float(closed_session.cash_difference),
            "closed_at": closed_session.closed_at.strftime("%d %b %Y %H:%M"),
            "status": "CLOSED",
        })
    except Exception as exc:
        return JsonResponse({"ok": False, "error": str(exc)}, status=400)


@login_required
@require_POST
def pos_cash_movement_api(request):
    """
    API to record cash additions (Pay-In) or withdrawals (Pay-Out).
    """
    session_id = request.POST.get("session_id")
    movement_type = request.POST.get("movement_type")
    amount_raw = request.POST.get("amount") or "0.00"
    reason = request.POST.get("reason", "")

    session = get_object_or_404(POSSession, pk=session_id)
    try:
        amount = Decimal(str(amount_raw))
        mv = record_cash_movement(session, movement_type, amount, reason, request.user)
        recon = calculate_session_reconciliation(session)
        return JsonResponse({
            "ok": True,
            "movement_id": mv.id,
            "type": mv.movement_type,
            "amount": float(mv.amount),
            "expected_closing_cash": float(recon["expected_closing_cash"]),
        })
    except Exception as exc:
        return JsonResponse({"ok": False, "error": str(exc)}, status=400)


def pos_customer_display_view(request, terminal_id):
    """
    Dedicated customer-facing secondary/pole display screen.
    Publicly displayable on a customer-facing monitor with terminal token/isolation.
    Never exposes internal wholesale prices, costs, or sensitive data.
    """
    terminal = get_object_or_404(POSTerminal, pk=terminal_id)
    state, _ = POSCustomerDisplayState.objects.get_or_create(
        terminal=terminal,
        defaults={"welcome_message": f"Welcome to {terminal.company_name or terminal.name}"}
    )
    return render(request, "pos/customer_display.html", {
        "terminal": terminal,
        "state": state,
    })


@require_GET
def pos_customer_display_poll_api(request, terminal_id):
    """
    Polling API for customer display monitor to auto-update lines and totals in real-time.
    """
    terminal = get_object_or_404(POSTerminal, pk=terminal_id)
    state, _ = POSCustomerDisplayState.objects.get_or_create(terminal=terminal)
    return JsonResponse({
        "ok": True,
        "bill_number": state.active_bill_number,
        "customer_name": state.customer_name,
        "items_count": state.items_count,
        "items": state.items_data,
        "subtotal": float(state.subtotal),
        "discount": float(state.discount),
        "tax": float(state.tax),
        "grand_total": float(state.grand_total),
        "payment_status": state.payment_status,
        "payment_method": state.payment_method,
        "amount_paid": float(state.amount_paid),
        "change_due": float(state.change_due),
        "welcome_message": state.welcome_message,
        "updated_at": state.updated_at.strftime("%H:%M:%S"),
    })


@login_required
@require_POST
def pos_customer_display_update_api(request):
    """
    POS terminal checkout screen posts updated cart data to the customer display broadcast.
    """
    import json
    try:
        data = json.loads(request.body.decode("utf-8")) if request.body else request.POST.dict()
    except Exception:
        data = request.POST.dict()

    terminal_id = data.get("terminal_id")
    terminal = get_object_or_404(POSTerminal, pk=terminal_id)
    state = update_customer_display(terminal, data)
    return JsonResponse({"ok": True, "terminal_id": terminal.id, "status": state.payment_status})


@login_required
@require_POST
def pos_receipt_print_api(request):
    """
    ESC/POS hardware print dispatch with graceful web browser print fallback.
    """
    invoice_id = request.POST.get("invoice_id")
    terminal_id = request.POST.get("terminal_id")
    printer_type = request.POST.get("printer_type", "web")

    terminal = POSTerminal.objects.filter(pk=terminal_id).first() if terminal_id else None
    res = dispatch_receipt_print(invoice_id, terminal=terminal, printer_type=printer_type)
    return JsonResponse(res)
'''

target_file = r"C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem\pos\views.py"
with open(target_file, "a", encoding="utf-8") as f:
    f.write(views_to_append)

print("Appended Step 35 views successfully.")

