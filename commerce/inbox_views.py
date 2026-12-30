from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from .models import Order, WhatsAppOrderInbox
from whatsapp.models import WhatsAppAccount, Bot


@login_required
def whatsapp_order_inbox(request):
    """
    Standardized WhatsApp Order Inbox with CRM Dashboard Design System.
    Tenant-isolated queue of captured WhatsApp orders, item matches, customer identity, and approval actions.
    """
    status = (request.GET.get("status") or "all").strip().lower()
    q = (request.GET.get("q") or "").strip()

    # Strict multi-tenant scoping
    base_qs = WhatsAppOrderInbox.objects.filter(owner=request.user)
    inbox_qs = base_qs.select_related("party", "order", "whatsapp_account")

    valid_statuses = {choice[0] for choice in WhatsAppOrderInbox.STATUS_CHOICES}
    if status in valid_statuses:
        inbox_qs = inbox_qs.filter(status=status)
    else:
        status = "all"

    if q:
        inbox_qs = inbox_qs.filter(
            Q(customer_name__icontains=q)
            | Q(mobile_number__icontains=q)
            | Q(raw_message__icontains=q)
            | Q(party__name__icontains=q)
        )

    # Dynamic status metrics
    status_counts = {key: base_qs.filter(status=key).count() for key, _label in WhatsAppOrderInbox.STATUS_CHOICES}
    status_counts["all"] = base_qs.count()
    urgent_count = status_counts.get("new", 0) + status_counts.get("manual_review", 0)
    approved_count = status_counts.get("approved", 0)
    rejected_count = status_counts.get("rejected", 0)

    # Pagination: 25 orders per page
    paginator = Paginator(inbox_qs.order_by("-created_at"), 25)
    page_obj = paginator.get_page(request.GET.get("page") or 1)

    parsed_total = 0
    missing_total = 0
    for entry in page_obj.object_list:
        items = entry.parsed_items if isinstance(entry.parsed_items, list) else []
        parsed_total += len(items)
        missing_total += sum(1 for item in items if isinstance(item, dict) and not item.get("matched"))

    whatsapp_accounts = WhatsAppAccount.objects.filter(owner=request.user, is_active=True)

    return render(
        request,
        "commerce/whatsapp_order_inbox.html",
        {
            "inbox": page_obj.object_list,
            "page_obj": page_obj,
            "status_filter": status,
            "q": q,
            "status_counts": status_counts,
            "urgent_count": urgent_count,
            "approved_count": approved_count,
            "rejected_count": rejected_count,
            "parsed_total": parsed_total,
            "missing_total": missing_total,
            "whatsapp_accounts": whatsapp_accounts,
            "metrics": {
                "total_orders": status_counts["all"],
                "needs_attention": urgent_count,
                "approved_orders": approved_count,
                "rejected_orders": rejected_count,
            },
        },
    )

