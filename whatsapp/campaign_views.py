"""
whatsapp.campaign_views
=======================
PHASE 6 — WhatsApp Campaign Reporting and Management Views.
"""
from __future__ import annotations

import datetime
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Q
from django.http import Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from whatsapp.models import BroadcastCampaign, Customer, WhatsAppAccount, WhatsAppMessage
from whatsapp.services.campaign_dispatch import resolve_campaign_recipients


@login_required
def campaign_reports_view(request):
    """
    Renders aggregated campaign reports and delivery metrics.
    Filters by tenant (request.user), account/provider, status, and date range.
    """
    owner = request.user
    accounts = WhatsAppAccount.objects.filter(owner=owner)

    qs = BroadcastCampaign.objects.filter(owner=owner).select_related("whatsapp_account")

    # Filter by account
    account_id = request.GET.get("account_id", "").strip()
    if account_id:
        qs = qs.filter(whatsapp_account_id=account_id)

    # Filter by status
    status = request.GET.get("status", "").strip().lower()
    if status:
        qs = qs.filter(status=status)

    # Filter by date range
    date_from = request.GET.get("date_from", "").strip()
    date_to = request.GET.get("date_to", "").strip()
    if date_from:
        try:
            df = datetime.date.fromisoformat(date_from)
            qs = qs.filter(created_at__date__gte=df)
        except Exception:
            pass
    if date_to:
        try:
            dt = datetime.date.fromisoformat(date_to)
            qs = qs.filter(created_at__date__lte=dt)
        except Exception:
            pass

    campaigns = list(qs.order_by("-created_at")[:100])

    # Aggregate metrics
    totals = {
        "queued": 0,
        "submitted": 0,
        "sent": 0,
        "delivered": 0,
        "read": 0,
        "failed": 0,
        "cancelled": 0,
    }
    for c in campaigns:
        st = c.stats or {}
        totals["queued"] += int(st.get("queued") or st.get("recipients") or 0)
        totals["submitted"] += int(st.get("submitted") or st.get("sent") or 0)
        totals["sent"] += int(st.get("sent") or 0)
        totals["delivered"] += int(st.get("delivered") or 0)
        totals["read"] += int(st.get("read") or 0)
        totals["failed"] += int(st.get("failed") or 0)
        totals["cancelled"] += int(st.get("cancelled") or 0)

    return render(
        request,
        "whatsapp/campaign_report.html",
        {
            "accounts": accounts,
            "campaigns": campaigns,
            "totals": totals,
            "selected_account_id": account_id,
            "selected_status": status,
            "date_from": date_from,
            "date_to": date_to,
        },
    )


@login_required
def campaign_preview_api(request, campaign_id):
    """
    JSON API providing recipient breakdown (eligible, ineligible, opted-out counts)
    and rendered message preview.
    """
    campaign = get_object_or_404(BroadcastCampaign, id=campaign_id, owner=request.user)
    summary = resolve_campaign_recipients(campaign=campaign)

    return JsonResponse({
        "ok": True,
        "campaign_id": str(campaign.id),
        "name": campaign.name,
        "text": campaign.text,
        "target_type": campaign.target_type,
        "counts": {
            "eligible": summary.eligible_count,
            "ineligible": summary.ineligible_count,
            "opted_out": summary.opted_out_count,
            "total_evaluated": summary.eligible_count + summary.ineligible_count + summary.opted_out_count,
        },
        "sample_recipients": summary.recipients[:10],
    })


@login_required
def campaign_detail_report(request, campaign_id):
    """
    Detailed log of a single campaign execution.
    """
    campaign = get_object_or_404(BroadcastCampaign, id=campaign_id, owner=request.user)
    messages_qs = WhatsAppMessage.objects.filter(
        owner=request.user,
        reference_type="whatsapp.BroadcastCampaign",
    ).order_by("-created_at")[:200]

    return render(
        request,
        "whatsapp/campaign_report.html",
        {
            "campaign": campaign,
            "campaigns": [campaign],
            "totals": campaign.stats or {},
            "messages": messages_qs,
        },
    )
