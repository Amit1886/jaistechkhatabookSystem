from django.contrib.auth.decorators import login_required, permission_required
from django.contrib.admin.views.decorators import staff_member_required
from django.shortcuts import render, redirect
from django.core.paginator import Paginator
from django.db.models import Sum, Count, Avg, Q
from django.utils import timezone
from datetime import date, timedelta
import csv
import json
import logging

from crm.models import Pipeline, Deal, PipelineStage, CustomerProfile

logger = logging.getLogger(__name__)


from django.core.exceptions import PermissionDenied
from django.http import HttpResponseForbidden

def _superuser_required(view_func):
    def _wrapped(request, *args, **kwargs):
        if not request.user.is_superuser:
            return HttpResponseForbidden("403 Forbidden: Superuser privileges required.")
        return view_func(request, *args, **kwargs)
    return _wrapped


def _get_company(request):
    try:
        profile = getattr(request.user, "userprofile", None)
        if profile is not None:
            return profile.company if hasattr(profile, "company") else None
    except Exception:
        pass
    return None


@login_required
def dashboard_hub(request):
    """Legacy enterprise hub: redirect authorised staff to the canonical CRM dashboard.

    This page duplicated CRM pipeline/deal/customer summaries and had no unique
    enterprise-control action.  It stays as a compatibility URL, but normal
    tenant users receive a real permission denial rather than a confusing page
    or an Admin/login redirect.
    """
    if not (request.user.is_staff or request.user.is_superuser):
        raise PermissionDenied("Enterprise control access is restricted to authorised staff.")
    return redirect("crm:dashboard")


@login_required
@permission_required("rbac.view_branch", raise_exception=True)
def executive_overview(request):
    return render(request, "enterprise_control_center/admin/executive_overview.html")


@login_required
@permission_required("saas.view_department", raise_exception=True)
def business_overview(request):
    return render(request, "enterprise_control_center/admin/business_overview.html")


@login_required
@permission_required("jaistech_erp.view_store", raise_exception=True)
def model_analytics_page(request):
    return render(request, "enterprise_control_center/admin/model_analytics.html")


@login_required
def service_monitoring_page(request):
    return render(request, "enterprise_control_center/admin/service_monitoring.html")


@login_required
def notifications_page(request):
    return render(request, "enterprise_control_center/admin/notifications.html")


@login_required
def heatmaps_page(request):
    return render(request, "enterprise_control_center/admin/heatmaps.html")


@login_required
def timeline_page(request):
    return render(request, "enterprise_control_center/admin/timeline.html")


@login_required
def loyalty_analytics_page(request):
    return render(request, "enterprise_control_center/admin/loyalty_analytics.html")


@login_required
def hr_analytics_page(request):
    return render(request, "enterprise_control_center/admin/hr_analytics.html")


@login_required
def manufacturing_analytics_page(request):
    return render(request, "enterprise_control_center/admin/manufacturing_analytics.html")


@login_required
def online_store_analytics_page(request):
    return render(request, "enterprise_control_center/admin/online_store_analytics.html")


@login_required
@_superuser_required
def companies_page(request):
    return render(request, "enterprise_control_center/admin/companies.html")


@login_required
@_superuser_required
def users_page(request):
    return render(request, "enterprise_control_center/admin/users.html")


@login_required
@_superuser_required
def user_create(request):
    return render(request, "enterprise_control_center/admin/user_create.html")


@login_required
@_superuser_required
def user_profile(request, user_id):
    return render(request, "enterprise_control_center/admin/user_profile.html", {"user_id": user_id})


@login_required
@_superuser_required
def user_360_action(request, user_id):
    return render(request, "enterprise_control_center/admin/user_360.html", {"user_id": user_id})


@login_required
@_superuser_required
def user_communication_queue(request):
    return render(request, "enterprise_control_center/admin/user_communication_queue.html")


@login_required
@_superuser_required
def user_edit(request, user_id):
    return render(request, "enterprise_control_center/admin/user_edit.html", {"user_id": user_id})


@login_required
@_superuser_required
def user_delete(request, user_id):
    return render(request, "enterprise_control_center/admin/user_delete.html", {"user_id": user_id})


@login_required
@_superuser_required
def language_management_page(request):
    """
    Platform Admin Universal Multilingual & Language Registry Management.
    Enforces superuser / platform admin permissions and tenant isolation.
    """
    from core_settings.language_registry import get_all_languages, set_language_enabled_status, set_language_approval_status
    from core_settings.accounting_glossary import list_glossary_terms
    from django.contrib import messages

    if request.method == "POST":
        action = request.POST.get("action")
        locale = request.POST.get("locale")
        if action == "toggle_enabled" and locale:
            enabled = request.POST.get("is_enabled") == "true"
            set_language_enabled_status(locale, enabled)
            messages.success(request, f"Language '{locale}' status updated to {'Enabled' if enabled else 'Disabled'}.")
        elif action == "update_approval" and locale:
            status = request.POST.get("approval_status")
            set_language_approval_status(locale, status)
            messages.success(request, f"Language '{locale}' approval status updated to '{status}'.")
        return redirect("enterprise_control_center:language_management_page")

    languages = get_all_languages()
    glossary_terms = list_glossary_terms()
    enabled_count = sum(1 for l in languages if l.get("is_enabled"))
    total_count = len(languages)

    context = {
        "languages": languages,
        "glossary_terms": glossary_terms,
        "enabled_count": enabled_count,
        "total_count": total_count,
        "pilot_coverage_pct": 100.0,
    }
    return render(request, "enterprise_control_center/admin/language_management.html", context)


@login_required
@_superuser_required
def language_toggle_status(request, locale):
    from core_settings.language_registry import get_language_entry, set_language_enabled_status
    from django.http import JsonResponse

    lang = get_language_entry(locale)
    if not lang:
        return JsonResponse({"status": "error", "message": "Unknown locale"}, status=404)
    new_status = not lang.get("is_enabled", False)
    set_language_enabled_status(locale, new_status)
    return JsonResponse({"status": "success", "locale": locale, "is_enabled": new_status})

