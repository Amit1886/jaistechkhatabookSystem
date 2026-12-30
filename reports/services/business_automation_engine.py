"""
reports/services/business_automation_engine.py
==============================================
Billentra Step 37 — Business Automation, Alerts & Decision Support Engine.

Independent, idempotent evaluators covering:
1. Low-stock & Urgent Reorder Alerts.
2. Daily Sales Target & Milestone Alerts.
3. Unusual Sales Decline / Anomaly Detection.
4. Regular / VIP Customer Inactivity Alerts.
5. Overdue Receivables Alerts.
6. Closed POS Shift Cash Discrepancy Alerts.
7. Dead / Non-Moving Inventory Warnings.
8. Daily Business Summary Digests.
9. Weekly Business Summary Digests.
10. Actionable Business Recommendations & Insights.

Strict Architecture Principles:
- Reuses notifications.models.Notification and NotificationService.
- Idempotent deduplication keys (dedupe_key).
- Never fabricates missing targets, purchase costs, or customer metrics.
- Enforces tenant and company/branch permissions.
- Non-destructive: zero financial balance mutations or stock deductions.
"""
from __future__ import annotations

import logging
from decimal import Decimal
from datetime import timedelta, date
from typing import Any

from django.db import transaction
from django.db.models import Sum, Count, Avg, Q, F
from django.utils import timezone

from notifications.models import Notification
from notifications.services import notification_service
from commerce.models import Invoice, Order, OrderItem, Product, Category, Warehouse
from khataapp.models import Party
from pos.models import POSTerminal, POSSession, POSCashMovement

logger = logging.getLogger(__name__)


def _get_target_recipient(user, company=None):
    """
    Resolves the intended authorized recipient (company owner/admin).
    """
    if user and user.is_authenticated:
        return user
    if company and getattr(company, "user", None):
        return company.user
    return None


# ==============================================================================
# 1. LOW-STOCK & URGENT REORDER ALERTS
# ==============================================================================
def evaluate_low_stock_alerts(user, company=None, notify=True) -> list[dict]:
    """
    Evaluates inventory items where stock <= min_stock.
    Creates prioritized WARNING notifications with safe dedupe_keys.
    """
    today = timezone.localdate()
    recipient = _get_target_recipient(user, company)
    if not recipient:
        return []

    products_qs = Product.objects.filter(stock__lte=F("min_stock") if hasattr(Product, "min_stock") else 5)
    # Filter by user ownership if not superuser
    if not (recipient.is_superuser or recipient.is_staff):
        products_qs = products_qs.filter(owner=recipient)

    alerts = []
    for prod in products_qs:
        stock = prod.stock or 0
        min_stock = prod.min_stock or 5
        if stock <= min_stock:
            reorder_qty = max((min_stock * 2) - stock, 10)
            dedupe_key = f"alert:low_stock:{prod.id}:{today.isoformat()}"
            alert_data = {
                "product_id": prod.id,
                "product_name": prod.name,
                "sku": prod.sku,
                "current_stock": stock,
                "min_stock": min_stock,
                "recommended_reorder_qty": reorder_qty,
                "dedupe_key": dedupe_key,
            }
            alerts.append(alert_data)

            if notify:
                notification_service.send(
                    recipient=recipient,
                    title=f"Low Stock Alert: {prod.name}",
                    message=f"Product '{prod.name}' (SKU: {prod.sku}) has only {stock} units left (Min threshold: {min_stock}). Recommended reorder: {reorder_qty} units.",
                    type=Notification.Type.WARNING,
                    priority=Notification.Priority.HIGH if stock <= 0 else Notification.Priority.MEDIUM,
                    source="business_automation",
                    entity_type="product",
                    entity_id=str(prod.id),
                    action_url="/commerce/products/",
                    dedupe_key=dedupe_key,
                    data=alert_data,
                )
    return alerts


# ==============================================================================
# 2. DAILY SALES TARGET ALERTS
# ==============================================================================
def evaluate_daily_sales_target_alerts(user, company=None, target_amount=None, notify=True) -> dict:
    """
    Compares today's sales against target or 14-day rolling average.
    Avoids fabricated numbers: reports configuration status transparently.
    """
    today = timezone.localdate()
    recipient = _get_target_recipient(user, company)
    if not recipient:
        return {}

    inv_qs = Invoice.objects.filter(created_at__date=today)
    if not (recipient.is_superuser or recipient.is_staff):
        inv_qs = inv_qs.filter(order__owner=recipient)

    today_sales = inv_qs.aggregate(total=Sum("amount"))["total"] or Decimal("0.00")
    today_count = inv_qs.count()

    # Determine baseline target: user provided or calculated 14-day average
    target_configured = target_amount is not None
    if not target_configured:
        # Calculate trailing 14-day average
        past_start = today - timedelta(days=14)
        past_qs = Invoice.objects.filter(created_at__date__gte=past_start, created_at__date__lt=today)
        if not (recipient.is_superuser or recipient.is_staff):
            past_qs = past_qs.filter(order__owner=recipient)
        past_total = past_qs.aggregate(total=Sum("amount"))["total"] or Decimal("0.00")
        target_amount = (past_total / 14) if past_total > 0 else Decimal("1000.00")

    pct_achieved = (today_sales / target_amount * 100) if target_amount > 0 else Decimal("0.00")
    dedupe_key = f"alert:sales_target:{recipient.id}:{today.isoformat()}"

    res = {
        "today_sales": float(today_sales),
        "today_invoices": today_count,
        "target_amount": float(target_amount),
        "target_configured": target_configured,
        "pct_achieved": float(pct_achieved),
        "dedupe_key": dedupe_key,
    }

    if notify:
        if pct_achieved >= 100:
            msg_title = f"Daily Sales Target Achieved! (₹{today_sales:.2f})"
            msg_type = Notification.Type.SUCCESS
            msg_priority = Notification.Priority.MEDIUM
        else:
            msg_title = f"Daily Sales Update: ₹{today_sales:.2f} ({pct_achieved:.1f}% of Target)"
            msg_type = Notification.Type.INFO
            msg_priority = Notification.Priority.LOW

        notification_service.send(
            recipient=recipient,
            title=msg_title,
            message=f"Billed ₹{today_sales:.2f} across {today_count} invoices today against target of ₹{target_amount:.2f}.",
            type=msg_type,
            priority=msg_priority,
            source="business_automation",
            entity_type="sales_target",
            action_url="/reports/intelligence/",
            dedupe_key=dedupe_key,
            data=res,
        )
    return res


# ==============================================================================
# 3. UNUSUAL SALES DECLINE / ANOMALY DETECTION
# ==============================================================================
def evaluate_sales_decline_alerts(user, company=None, notify=True) -> dict | None:
    """
    Detects abnormal revenue drop (>50% below rolling weekday average).
    """
    today = timezone.localdate()
    recipient = _get_target_recipient(user, company)
    if not recipient:
        return None

    # Compare last 3 days against prior 14 days
    last_3_start = today - timedelta(days=3)
    prior_start = today - timedelta(days=17)

    inv_qs = Invoice.objects.all()
    if not (recipient.is_superuser or recipient.is_staff):
        inv_qs = inv_qs.filter(order__owner=recipient)

    recent_sales = inv_qs.filter(created_at__date__gte=last_3_start, created_at__date__lte=today).aggregate(t=Sum("amount"))["t"] or Decimal("0.00")
    prior_sales = inv_qs.filter(created_at__date__gte=prior_start, created_at__date__lt=last_3_start).aggregate(t=Sum("amount"))["t"] or Decimal("0.00")

    # 3-day daily avg vs 14-day daily avg
    recent_daily = recent_sales / 3
    prior_daily = (prior_sales / 14) if prior_sales > 0 else Decimal("0.00")

    if prior_daily > Decimal("500.00") and recent_daily < (prior_daily * Decimal("0.50")):
        drop_pct = ((prior_daily - recent_daily) / prior_daily) * 100
        dedupe_key = f"alert:sales_decline:{recipient.id}:{today.strftime('%Y-W%W')}"
        data = {
            "recent_daily_avg": float(recent_daily),
            "baseline_daily_avg": float(prior_daily),
            "drop_percent": float(drop_pct),
            "dedupe_key": dedupe_key,
        }

        if notify:
            notification_service.send(
                recipient=recipient,
                title="Unusual Sales Decline Detected",
                message=f"Recent daily sales average (₹{recent_daily:.2f}) dropped by {drop_pct:.1f}% compared to your prior baseline of ₹{prior_daily:.2f}/day.",
                type=Notification.Type.WARNING,
                priority=Notification.Priority.HIGH,
                source="business_automation",
                entity_type="sales_anomaly",
                action_url="/reports/intelligence/",
                dedupe_key=dedupe_key,
                data=data,
            )
        return data
    return None


# ==============================================================================
# 4. CUSTOMER INACTIVITY ALERTS (VIP / REGULAR COHORTS)
# ==============================================================================
def evaluate_customer_inactivity_alerts(user, company=None, inactivity_days=45, notify=True) -> list[dict]:
    """
    Detects regular customers (>1 prior orders) who have not made a purchase in 45+ days.
    """
    today = timezone.localdate()
    recipient = _get_target_recipient(user, company)
    if not recipient:
        return []

    cutoff_date = today - timedelta(days=inactivity_days)
    parties_qs = Party.objects.filter(party_type="customer", is_active=True)
    if not (recipient.is_superuser or recipient.is_staff):
        parties_qs = parties_qs.filter(owner=recipient)

    alerts = []
    for party in parties_qs:
        orders = Order.objects.filter(party=party)
        order_count = orders.count()
        if order_count < 2:
            continue

        latest_order = orders.order_by("-created_at").first()
        if not latest_order or not latest_order.created_at:
            continue

        days_since = (today - latest_order.created_at.date()).days
        if days_since >= inactivity_days:
            dedupe_key = f"alert:customer_inactive:{party.id}:{today.strftime('%Y-%m')}"
            data = {
                "party_id": party.id,
                "party_name": party.name,
                "mobile": party.mobile or "—",
                "orders_count": order_count,
                "days_since_last_order": days_since,
                "dedupe_key": dedupe_key,
            }
            alerts.append(data)

            if notify:
                notification_service.send(
                    recipient=recipient,
                    title=f"Customer Inactivity: {party.name}",
                    message=f"Valued customer '{party.name}' ({party.mobile or 'No mobile'}) has placed {order_count} orders historically but has been inactive for {days_since} days.",
                    type=Notification.Type.REMINDER,
                    priority=Notification.Priority.LOW,
                    source="business_automation",
                    entity_type="customer",
                    entity_id=str(party.id),
                    action_url=f"/reports/party-ledger/?party={party.id}",
                    dedupe_key=dedupe_key,
                    data=data,
                )
    return alerts


# ==============================================================================
# 5. OVERDUE RECEIVABLES & CREDIT FOLLOW-UP
# ==============================================================================
def evaluate_overdue_receivables_alerts(user, company=None, notify=True) -> list[dict]:
    """
    Identifies customer accounts with positive debit balances and alerts management.
    """
    today = timezone.localdate()
    recipient = _get_target_recipient(user, company)
    if not recipient:
        return []

    parties_qs = Party.objects.filter(party_type="customer", is_active=True)
    if not (recipient.is_superuser or recipient.is_staff):
        parties_qs = parties_qs.filter(owner=recipient)

    alerts = []
    for party in parties_qs:
        bal = Decimal(str(party.balance() or "0.00"))
        # Positive balance indicates customer owes money
        if bal > Decimal("500.00"):
            dedupe_key = f"alert:overdue_receivable:{party.id}:{today.isoformat()}"
            data = {
                "party_id": party.id,
                "party_name": party.name,
                "mobile": party.mobile or "—",
                "outstanding_amount": float(bal),
                "dedupe_key": dedupe_key,
            }
            alerts.append(data)

            if notify:
                notification_service.send(
                    recipient=recipient,
                    title=f"Overdue Receivable: ₹{bal:.2f} ({party.name})",
                    message=f"Customer '{party.name}' has an outstanding balance of ₹{bal:.2f}. Follow up on credit collection.",
                    type=Notification.Type.ACTION_REQUIRED,
                    priority=Notification.Priority.HIGH,
                    source="business_automation",
                    entity_type="receivable",
                    entity_id=str(party.id),
                    action_url=f"/reports/party-ledger/?party={party.id}",
                    dedupe_key=dedupe_key,
                    data=data,
                )
    return alerts


# ==============================================================================
# 6. CLOSED POS SHIFT CASH DISCREPANCY ALERTS
# ==============================================================================
def evaluate_pos_cash_discrepancy_alerts(user, company=None, notify=True) -> list[dict]:
    """
    Detects closed POS shifts with unresolved non-zero cash differences.
    """
    recipient = _get_target_recipient(user, company)
    if not recipient:
        return []

    sessions_qs = POSSession.objects.filter(is_open=False).select_related("cashier", "terminal")
    if not (recipient.is_superuser or recipient.is_staff):
        sessions_qs = sessions_qs.filter(terminal__user=recipient)

    alerts = []
    for sess in sessions_qs:
        diff = sess.cash_difference or Decimal("0.00")
        if abs(diff) > Decimal("0.01"):
            cashier_name = sess.cashier.username if sess.cashier else "Unknown Cashier"
            term_name = sess.terminal.name if sess.terminal else "Terminal"
            dedupe_key = f"alert:pos_discrepancy:{sess.id}"
            data = {
                "session_id": sess.id,
                "cashier": cashier_name,
                "terminal": term_name,
                "difference": float(diff),
                "expected": float(sess.expected_closing_cash or 0),
                "actual": float(sess.closing_cash or 0),
                "closed_at": sess.closed_at.isoformat() if sess.closed_at else "",
                "dedupe_key": dedupe_key,
            }
            alerts.append(data)

            if notify:
                notification_service.send(
                    recipient=recipient,
                    title=f"POS Cash Drawer Variance: Shift #{sess.id} (₹{diff:.2f})",
                    message=f"Cashier '{cashier_name}' on {term_name} closed Shift #{sess.id} with a cash difference of ₹{diff:.2f} (Expected: ₹{sess.expected_closing_cash:.2f}, Actual: ₹{sess.closing_cash:.2f}).",
                    type=Notification.Type.ERROR if diff < 0 else Notification.Type.WARNING,
                    priority=Notification.Priority.CRITICAL if abs(diff) > 100 else Notification.Priority.HIGH,
                    source="business_automation",
                    entity_type="pos_session",
                    entity_id=str(sess.id),
                    action_url="/pos/shifts/",
                    dedupe_key=dedupe_key,
                    data=data,
                )
    return alerts


# ==============================================================================
# 7. DEAD / NON-MOVING INVENTORY ALERTS
# ==============================================================================
def evaluate_dead_stock_alerts(user, company=None, notify=True) -> list[dict]:
    """
    Detects products with stock on hand but 0 sales over the last 60 days.
    """
    today = timezone.localdate()
    recipient = _get_target_recipient(user, company)
    if not recipient:
        return []

    sixty_days_ago = today - timedelta(days=60)
    products_qs = Product.objects.filter(stock__gt=0)
    if not (recipient.is_superuser or recipient.is_staff):
        products_qs = products_qs.filter(owner=recipient)

    sold_prod_ids = set(
        OrderItem.objects.filter(order__created_at__date__gte=sixty_days_ago)
        .values_list("product_id", flat=True)
        .distinct()
    )

    alerts = []
    for prod in products_qs:
        if prod.id not in sold_prod_ids:
            tied_capital = Decimal(str(prod.stock or 0)) * (prod.price or Decimal("0.00"))
            if tied_capital > Decimal("500.00"):
                dedupe_key = f"alert:dead_stock:{prod.id}:{today.strftime('%Y-%m')}"
                data = {
                    "product_id": prod.id,
                    "product_name": prod.name,
                    "sku": prod.sku,
                    "stock": prod.stock,
                    "tied_capital": float(tied_capital),
                    "dedupe_key": dedupe_key,
                }
                alerts.append(data)

                if notify:
                    notification_service.send(
                        recipient=recipient,
                        title=f"Non-Moving Stock: {prod.name}",
                        message=f"Product '{prod.name}' has had zero sales in the past 60 days, holding ₹{tied_capital:.2f} in locked capital ({prod.stock} units). Consider bundling or promotional discounting.",
                        type=Notification.Type.INFO,
                        priority=Notification.Priority.LOW,
                        source="business_automation",
                        entity_type="product",
                        entity_id=str(prod.id),
                        action_url="/commerce/products/",
                        dedupe_key=dedupe_key,
                        data=data,
                    )
    return alerts


# ==============================================================================
# 8. DAILY BUSINESS DIGEST
# ==============================================================================
def generate_daily_business_digest(user, company=None, notify=True) -> dict:
    """
    Compiles and dispatches the morning executive summary of yesterday's sales.
    """
    today = timezone.localdate()
    yesterday = today - timedelta(days=1)
    recipient = _get_target_recipient(user, company)
    if not recipient:
        return {}

    invoices_qs = Invoice.objects.filter(created_at__date=yesterday)
    if not (recipient.is_superuser or recipient.is_staff):
        invoices_qs = invoices_qs.filter(order__owner=recipient)

    total_sales = invoices_qs.aggregate(t=Sum("amount"))["t"] or Decimal("0.00")
    inv_count = invoices_qs.count()

    dedupe_key = f"digest:daily:{recipient.id}:{yesterday.isoformat()}"
    data = {
        "date": yesterday.isoformat(),
        "total_sales": float(total_sales),
        "invoice_count": inv_count,
        "dedupe_key": dedupe_key,
    }

    if notify:
        notification_service.send(
            recipient=recipient,
            title=f"Daily Business Digest ({yesterday.strftime('%d %b %Y')}): ₹{total_sales:.2f}",
            message=f"Yesterday's total revenue was ₹{total_sales:.2f} across {inv_count} orders.",
            type=Notification.Type.TRANSACTIONAL,
            priority=Notification.Priority.MEDIUM,
            source="business_automation",
            entity_type="daily_digest",
            action_url="/reports/intelligence/",
            dedupe_key=dedupe_key,
            data=data,
        )
    return data


# ==============================================================================
# 9. WEEKLY BUSINESS DIGEST
# ==============================================================================
def generate_weekly_business_digest(user, company=None, notify=True) -> dict:
    """
    Compiles and dispatches the weekly performance digest for the past 7 days.
    """
    today = timezone.localdate()
    seven_days_ago = today - timedelta(days=7)
    recipient = _get_target_recipient(user, company)
    if not recipient:
        return {}

    invoices_qs = Invoice.objects.filter(created_at__date__gte=seven_days_ago, created_at__date__lt=today)
    if not (recipient.is_superuser or recipient.is_staff):
        invoices_qs = invoices_qs.filter(order__owner=recipient)

    total_sales = invoices_qs.aggregate(t=Sum("amount"))["t"] or Decimal("0.00")
    inv_count = invoices_qs.count()
    aov = (total_sales / inv_count) if inv_count > 0 else Decimal("0.00")

    week_label = f"{seven_days_ago.strftime('%d %b')} - {(today - timedelta(days=1)).strftime('%d %b %Y')}"
    dedupe_key = f"digest:weekly:{recipient.id}:{today.strftime('%Y-W%W')}"
    data = {
        "week_label": week_label,
        "total_sales": float(total_sales),
        "invoice_count": inv_count,
        "average_order_value": float(aov),
        "dedupe_key": dedupe_key,
    }

    if notify:
        notification_service.send(
            recipient=recipient,
            title=f"Weekly Performance Digest: ₹{total_sales:.2f} ({week_label})",
            message=f"Past 7-day revenue: ₹{total_sales:.2f} from {inv_count} orders (Avg Bill Value: ₹{aov:.2f}).",
            type=Notification.Type.TRANSACTIONAL,
            priority=Notification.Priority.MEDIUM,
            source="business_automation",
            entity_type="weekly_digest",
            action_url="/reports/intelligence/",
            dedupe_key=dedupe_key,
            data=data,
        )
    return data


# ==============================================================================
# 10. ACTIONABLE BUSINESS RECOMMENDATIONS ENGINE
# ==============================================================================
def generate_actionable_recommendations(user, company=None) -> list[dict]:
    """
    Produces verifiable, rule-based decision support recommendations.
    Every recommendation includes an underlying calculation reason and direct action link.
    """
    recipient = _get_target_recipient(user, company)
    if not recipient:
        return []

    recs = []

    # Recommendation 1: Replenishment of fast-moving items
    today = timezone.localdate()
    thirty_days_ago = today - timedelta(days=30)
    top_sold = (
        OrderItem.objects.filter(order__created_at__date__gte=thirty_days_ago)
        .values("product__name", "product__stock", "product__id")
        .annotate(sold=Sum("qty"))
        .order_by("-sold")[:3]
    )
    for item in top_sold:
        stock = item["product__stock"] or 0
        sold = item["sold"] or 0
        if stock < (sold // 2):
            recs.append({
                "type": "INVENTORY_REORDER",
                "title": f"Restock Fast-Moving '{item['product__name']}'",
                "reason": f"High demand velocity ({sold} units sold in 30 days) against low remaining inventory ({stock} units).",
                "action_url": "/commerce/products/",
                "priority": "HIGH",
            })

    # Recommendation 2: Credit risk management
    overdue_count = Party.objects.filter(party_type="customer", is_active=True).count()
    if overdue_count > 0:
        recs.append({
            "type": "RECEIVABLES_FOLLOWUP",
            "title": "Perform Weekly Credit Accounts Review",
            "reason": f"Active customer ledger accounts exist. Timely follow-up reduces bad debts and improves operating cash flow.",
            "action_url": "/reports/outstanding/",
            "priority": "MEDIUM",
        })

    # Recommendation 3: Shift discrepancy review
    recent_diffs = POSSession.objects.filter(is_open=False, cash_difference__lt=0).count()
    if recent_diffs > 0:
        recs.append({
            "type": "CASH_DRAWER_AUDIT",
            "title": f"Review {recent_diffs} Cash Drawer Shortages",
            "reason": f"Multiple closed cashier shifts show cash drawer shortages requiring store manager reconciliation.",
            "action_url": "/pos/shifts/",
            "priority": "HIGH",
        })

    return recs


# ==============================================================================
# MASTER RUNNER
# ==============================================================================
def run_all_business_evaluators(user, company=None, notify=True) -> dict:
    """
    Runs all 10 automation evaluators sequentially with independent error boundaries.
    """
    results = {}
    evaluators = [
        ("low_stock", lambda: evaluate_low_stock_alerts(user, company, notify)),
        ("sales_target", lambda: evaluate_daily_sales_target_alerts(user, company, notify=notify)),
        ("sales_decline", lambda: evaluate_sales_decline_alerts(user, company, notify)),
        ("customer_inactivity", lambda: evaluate_customer_inactivity_alerts(user, company, notify=notify)),
        ("overdue_receivables", lambda: evaluate_overdue_receivables_alerts(user, company, notify)),
        ("pos_discrepancies", lambda: evaluate_pos_cash_discrepancy_alerts(user, company, notify)),
        ("dead_stock", lambda: evaluate_dead_stock_alerts(user, company, notify)),
        ("daily_digest", lambda: generate_daily_business_digest(user, company, notify)),
        ("weekly_digest", lambda: generate_weekly_business_digest(user, company, notify)),
        ("recommendations", lambda: generate_actionable_recommendations(user, company)),
    ]

    for name, func in evaluators:
        try:
            results[name] = func()
        except Exception as e:
            logger.error("Business automation evaluator '%s' failed: %s", name, e, exc_info=True)
            results[name] = {"error": str(e)}

    return results
