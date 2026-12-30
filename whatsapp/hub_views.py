"""
whatsapp.hub_views
==================
Frontend views for the WhatsApp Hub Integration Dashboard (Phase 4).

Serves the hub dashboard page with real server-side context.
All heavy data is loaded asynchronously by the frontend via the
hub REST API (/api/v1/whatsapp/hub/).

Endpoint:
  GET  /whatsapp/hub/   —  main hub dashboard (requires login)
"""
from __future__ import annotations

import json
import logging

from django.contrib.auth.decorators import login_required
from django.shortcuts import render
from django.utils import timezone

from whatsapp.models import WhatsAppAccount, ProviderSwitchLog

logger = logging.getLogger(__name__)


@login_required
def whatsapp_hub_dashboard(request):
    """
    Render the WhatsApp Hub Integration Dashboard.

    Provides lightweight server-rendered context so the page shell
    is meaningful before JavaScript finishes loading.
    All live status / capabilities are fetched by the browser via
    the hub REST API (/api/v1/whatsapp/hub/).
    """
    accounts = list(
        WhatsAppAccount.objects.filter(owner=request.user)
        .order_by("-is_active_provider", "-updated_at")
    )

    active_account = next((a for a in accounts if a.is_active_provider), None)

    # Last 5 switch-log entries for the initial server render
    recent_logs = list(
        ProviderSwitchLog.objects.filter(owner=request.user)
        .select_related("from_account", "to_account")
        .order_by("-created_at")[:5]
    )

    # Provider options for switcher UI
    provider_choices = [
        {"key": p.value, "label": p.label}
        for p in WhatsAppAccount.Provider
    ]

    # Status colour/icon map passed as JSON so JS can reuse it
    status_meta = {
        "active":            {"color": "success",   "icon": "bi-check-circle-fill",        "label": "Active"},
        "connected":         {"color": "info",      "icon": "bi-wifi",                     "label": "Connected"},
        "connecting":        {"color": "warning",   "icon": "bi-arrow-repeat",             "label": "Connecting…"},
        "disconnected":      {"color": "secondary", "icon": "bi-wifi-off",                 "label": "Disconnected"},
        "not_configured":    {"color": "secondary", "icon": "bi-question-circle",          "label": "Not Configured"},
        "paused":            {"color": "warning",   "icon": "bi-pause-circle",             "label": "Paused"},
        "error":             {"color": "danger",    "icon": "bi-exclamation-triangle-fill","label": "Error"},
        "disabled":          {"color": "dark",      "icon": "bi-slash-circle",             "label": "Disabled"},
        "disabled_by_admin": {"color": "dark",      "icon": "bi-shield-exclamation",       "label": "Disabled by Admin"},
    }

    context = {
        "page_title": "WhatsApp Hub",
        "accounts": accounts,
        "active_account": active_account,
        "recent_logs": recent_logs,
        "account_count": len(accounts),
        "provider_choices": provider_choices,
        "status_meta_json": json.dumps(status_meta),
        "now": timezone.now(),
    }
    return render(request, "whatsapp/hub_dashboard.html", context)
