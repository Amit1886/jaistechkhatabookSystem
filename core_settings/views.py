from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.http import HttpResponse, JsonResponse
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ObjectDoesNotExist, PermissionDenied, ValidationError
from django.db.utils import OperationalError, ProgrammingError
from django.views.decorators.http import require_POST
import json
from django.urls import reverse

from core_settings.permissions import has_feature
from core_settings.models import CompanySettings, UISettings, AppSettings
from core_settings.services import (
    get_settings_payload,
    apply_updates,
    undo_last_change,
    build_ai_hints,
    get_status_cards,
)
from khataapp.models import UserProfile
from billing.models import Plan, PlanPermissions
from billing.models import FeatureRegistry, UserFeatureOverride
from django.contrib.auth import get_user_model
from validation.models import FraudAlert
from vendors.models import Vendor


@login_required
def team_support_mapping(request):
    """Superadmin-only, explicit bridge to Platform Identity ownership."""
    if not request.user.is_superuser:
        raise PermissionDenied("Only a superadmin may approve Team & Support tenant mappings.")

    from apps.platform.identity.models import Branch, Company, Tenant
    from core_settings.models import TeamSupportTenantMapping

    try:
        if request.method == "POST":
            if request.POST.get("confirmation") != "MAP":
                messages.error(request, "Type MAP to explicitly confirm this one-way mapping.")
            else:
                from core_settings.team_support_mapping import approve_team_support_mapping

                mapping, created = approve_team_support_mapping(
                    crm_company_id=request.POST.get("crm_company"),
                    tenant_id=request.POST.get("tenant"),
                    platform_company_id=request.POST.get("platform_company"),
                    branch_id=request.POST.get("branch") or None,
                    actor=request.user,
                    note=request.POST.get("note", ""),
                )
                if created:
                    messages.success(request, f"Mapping approved for {mapping.crm_company.company_name}.")
                else:
                    messages.info(request, "That exact mapping was already approved; no record was changed.")
                return redirect("core_settings:team_support_mapping")

        context = {
            "mappings": TeamSupportTenantMapping.objects.select_related(
                "crm_company", "tenant", "platform_company", "branch", "approved_by"
            ).order_by("crm_company__company_name"),
            "crm_companies": CompanySettings.objects.order_by("company_name", "pk"),
            "tenants": Tenant.objects.filter(status=Tenant.Status.ACTIVE).order_by("name"),
            "platform_companies": Company.objects.filter(is_active=True, tenant__status=Tenant.Status.ACTIVE).select_related("tenant").order_by("tenant__name", "name"),
            "branches": Branch.objects.filter(is_active=True, tenant__status=Tenant.Status.ACTIVE).select_related("tenant", "company").order_by("tenant__name", "company__name", "name"),
        }
    except (OperationalError, ProgrammingError):
        context = {"migration_required": True, "mappings": []}
    except (ObjectDoesNotExist, ValidationError, ValueError) as exc:
        messages.error(request, str(exc))
        return redirect("core_settings:team_support_mapping")

    return render(request, "core_settings/team_support_mapping.html", context)


def party_disabled(request):
    return HttpResponse("❌ Party module disabled by admin")


@login_required
def settings_dashboard(request):
    """Main settings dashboard with plan-wise permissions"""

    # Get user's plan and permissions
    user_profile = UserProfile.objects.filter(user=request.user).first()
    user_plan = user_profile.plan if user_profile else None
    plan_permissions = user_plan.get_permissions() if user_plan else None

    # 🔐 Subscription permission
    if (not (request.user.is_staff or request.user.is_superuser)) and (not has_feature(request.user, "settings.advanced")):
        return HttpResponse("❌ Your plan does not allow Settings access")

    company, _ = CompanySettings.objects.get_or_create(id=1, defaults={"company_name": "Billentra Merchant"})
    ui, _ = UISettings.objects.get_or_create(id=1, defaults={"primary_color": "#0f766e", "secondary_color": "#6366f1", "theme_mode": "light", "sidebar_position": "left"})
    from datetime import date
    app, _ = AppSettings.objects.get_or_create(
        id=1,
        defaults={
            "company_name": "Billentra Merchant",
            "currency_symbol": "₹",
            "financial_year_start": date(date.today().year, 4, 1),
        }
    )

    if request.method == "POST":

        # 🏢 Company
        if has_feature(request.user, "company"):
            company.company_name = request.POST.get("company_name")
            company.mobile = request.POST.get("mobile")
            company.email = request.POST.get("email")
            company.save()

        # 🎨 UI
        if has_feature(request.user, "ui"):
            ui.primary_color = request.POST.get("primary_color")
            ui.secondary_color = request.POST.get("secondary_color")
            ui.theme_mode = request.POST.get("theme_mode")
            ui.sidebar_position = request.POST.get("sidebar_position")
            ui.save()

        messages.success(request, "✅ Settings Updated Successfully")
        return redirect("core_settings:dashboard")

    return render(request, "core_settings/dashboard.html", {
        "company": company,
        "ui": ui,
        "app": app,
        "user_plan": user_plan,
        "plan_permissions": plan_permissions,
    })


@login_required
def plan_permissions_view(request):
    """View all plans and their permissions - Admin Only"""
    
    if not request.user.is_staff and not request.user.is_superuser:
        return HttpResponse("❌ Admin access required")

    if request.method == "POST":
        plan_id = request.POST.get("plan_id")
        plan = Plan.objects.filter(id=plan_id).first()
        if not plan:
            messages.error(request, "Plan not found.")
            return redirect("core_settings:plan_permissions")

        perms = plan.get_permissions()

        bool_fields = [
            "allow_dashboard",
            "allow_reports",
            "allow_pdf_export",
            "allow_excel_export",
            "allow_analytics",
            "allow_add_party",
            "allow_edit_party",
            "allow_delete_party",
            "allow_add_transaction",
            "allow_edit_transaction",
            "allow_delete_transaction",
            "allow_bulk_transaction",
            "allow_commerce",
            "allow_warehouse",
            "allow_orders",
            "allow_inventory",
            "allow_whatsapp",
            "allow_sms",
            "allow_email",
            "allow_ledger",
            "allow_credit_report",
            "allow_settings",
            "allow_users",
            "allow_api_access",
        ]

        for field in bool_fields:
            setattr(perms, field, request.POST.get(field) == "on")

        max_parties = request.POST.get("max_parties")
        if max_parties is not None and str(max_parties).isdigit():
            perms.max_parties = int(max_parties)

        perms.save()
        messages.success(request, f"Permissions updated for {plan.name}.")
        return redirect("core_settings:plan_permissions")
    
    plans = Plan.objects.filter(active=True).prefetch_related('permissions')
    
    return render(request, "core_settings/plan_permissions.html", {
        "plans": plans,
    })


@login_required
def user_feature_overrides_view(request):
    if not request.user.is_staff and not request.user.is_superuser:
        return HttpResponse("❌ Admin access required")

    User = get_user_model()
    users = User.objects.filter(is_active=True).order_by("email")
    features = FeatureRegistry.objects.filter(active=True).order_by("group", "label")

    selected_user_id = request.GET.get("user_id") or (users.first().id if users.exists() else None)
    selected_user = User.objects.filter(id=selected_user_id).first() if selected_user_id else None

    if request.method == "POST":
        selected_user_id = request.POST.get("user_id")
        selected_user = User.objects.filter(id=selected_user_id).first()
        if not selected_user:
            messages.error(request, "User not found.")
            return redirect("core_settings:user_feature_overrides")

        # Clear existing overrides
        UserFeatureOverride.objects.filter(user=selected_user).delete()

        for feature in features:
            field_name = f"feature_{feature.id}"
            if field_name in request.POST:
                UserFeatureOverride.objects.create(
                    user=selected_user,
                    feature=feature,
                    is_enabled=True
                )

        messages.success(request, "User overrides updated.")
        return redirect(f"{reverse('core_settings:user_feature_overrides')}?user_id={selected_user.id}")

    overrides = {}
    if selected_user:
        for ov in UserFeatureOverride.objects.filter(user=selected_user):
            overrides[ov.feature_id] = ov.is_enabled

    return render(request, "core_settings/user_feature_overrides.html", {
        "users": users,
        "features": features,
        "selected_user": selected_user,
        "overrides": overrides,
    })


@login_required
def user_permissions_view(request):
    """View current user's plan permissions"""
    
    user_profile = UserProfile.objects.filter(user=request.user).first()
    user_plan = user_profile.plan if user_profile else None
    plan_permissions = user_plan.get_permissions() if user_plan else None
    
    if not user_plan:
        messages.error(request, "❌ No plan assigned to your account")
        return redirect("accounts:dashboard")
    
    # Get all permission fields
    permission_categories = {
        "📊 Dashboard & Reports": {
            "allow_dashboard": plan_permissions.allow_dashboard if plan_permissions else False,
            "allow_reports": plan_permissions.allow_reports if plan_permissions else False,
            "allow_pdf_export": plan_permissions.allow_pdf_export if plan_permissions else False,
            "allow_excel_export": plan_permissions.allow_excel_export if plan_permissions else False,
            "allow_analytics": plan_permissions.allow_analytics if plan_permissions else False,
        },
        "👥 Party Management": {
            "allow_add_party": plan_permissions.allow_add_party if plan_permissions else False,
            "allow_edit_party": plan_permissions.allow_edit_party if plan_permissions else False,
            "allow_delete_party": plan_permissions.allow_delete_party if plan_permissions else False,
            "max_parties": plan_permissions.max_parties if plan_permissions else 0,
        },
        "💰 Transactions": {
            "allow_add_transaction": plan_permissions.allow_add_transaction if plan_permissions else False,
            "allow_edit_transaction": plan_permissions.allow_edit_transaction if plan_permissions else False,
            "allow_delete_transaction": plan_permissions.allow_delete_transaction if plan_permissions else False,
            "allow_bulk_transaction": plan_permissions.allow_bulk_transaction if plan_permissions else False,
        },
        "📦 Commerce & Warehouse": {
            "allow_commerce": plan_permissions.allow_commerce if plan_permissions else False,
            "allow_warehouse": plan_permissions.allow_warehouse if plan_permissions else False,
            "allow_orders": plan_permissions.allow_orders if plan_permissions else False,
            "allow_inventory": plan_permissions.allow_inventory if plan_permissions else False,
        },
        "📱 Communication": {
            "allow_whatsapp": plan_permissions.allow_whatsapp if plan_permissions else False,
            "allow_sms": plan_permissions.allow_sms if plan_permissions else False,
            "allow_email": plan_permissions.allow_email if plan_permissions else False,
        },
        "📊 Ledger & Credit": {
            "allow_ledger": plan_permissions.allow_ledger if plan_permissions else False,
            "allow_credit_report": plan_permissions.allow_credit_report if plan_permissions else False,
        },
        "🔧 Admin & Settings": {
            "allow_settings": plan_permissions.allow_settings if plan_permissions else False,
            "allow_users": plan_permissions.allow_users if plan_permissions else False,
            "allow_api_access": plan_permissions.allow_api_access if plan_permissions else False,
        },
    }
    
    return render(request, "core_settings/user_permissions.html", {
        "user_plan": user_plan,
        "permission_categories": permission_categories,
    })


# ---------------- Unified Settings Center ----------------

@login_required
def settings_center(request):
    if (not (request.user.is_staff or request.user.is_superuser)) and (not has_feature(request.user, "settings.advanced")):
        return HttpResponse("Your plan does not allow Settings access")
    payload = get_settings_payload(request.user)
    ai_hints = build_ai_hints(payload)
    status_cards = get_status_cards(payload)
    if request.user.is_staff or request.user.is_superuser:
        open_alerts = FraudAlert.objects.filter(status=FraudAlert.Status.OPEN).count()
    else:
        open_alerts = FraudAlert.objects.filter(owner=request.user, status=FraudAlert.Status.OPEN).count()
    vendor = Vendor.objects.filter(owner=request.user, is_active=True).first()
    return render(request, "core_settings/settings_dashboard.html", {
        "settings_payload": payload,
        "ai_hints": ai_hints,
        "status_cards": status_cards,
        "open_alerts_count": open_alerts,
        "vendor": vendor,
    })


@login_required
def api_settings_all(request):
    payload = get_settings_payload(request.user)
    response = {
        "status": "ok",
        "settings": payload,
        "ai_hints": build_ai_hints(payload),
        "status_cards": get_status_cards(payload),
    }
    return JsonResponse(response)


@login_required
@require_POST
def api_settings_update(request):
    try:
        payload = json.loads(request.body.decode("utf-8"))
    except json.JSONDecodeError:
        return JsonResponse({"status": "error", "message": "Invalid JSON"}, status=400)

    action = payload.get("action", "update")
    if action == "undo":
        key = payload.get("key")
        if not key:
            return JsonResponse({"status": "error", "message": "Missing key"}, status=400)
        value = undo_last_change(request.user, key)
        if value is None:
            return JsonResponse({"status": "error", "message": "Nothing to undo"}, status=400)
        return JsonResponse({"status": "ok", "key": key, "value": value})

    updates = payload.get("updates", [])
    results = apply_updates(request.user, updates)
    return JsonResponse({"status": "ok", "results": results})


@login_required
def language_readiness_dashboard_view(request):
    """
    Phase 13D-6 Global Language Readiness & Controlled Activation Dashboard.
    Staff/Admin only view.
    """
    if not (request.user.is_staff or request.user.is_superuser):
        raise PermissionDenied("Language readiness dashboard requires staff permission.")

    from core_settings.language_registry import get_all_registered_languages, get_enabled_languages

    all_langs = get_all_registered_languages()
    enabled = get_enabled_languages()

    context = {
        "languages": all_langs,
        "total_registered": len(all_langs),
        "total_enabled": len(enabled),
        "total_roadmap": len(all_langs) - len(enabled),
    }
    return render(request, "core_settings/language_readiness_dashboard.html", context)


@login_required
def api_language_qa_audit_view(request):
    """API endpoint to run automated QA audit for a language."""
    if not (request.user.is_staff or request.user.is_superuser):
        raise PermissionDenied("Staff permission required.")

    from core_settings.language_qa_engine import LanguageQAEngine

    lang_code = request.GET.get("lang", "hi")
    report = LanguageQAEngine.run_qa_audit(lang_code)
    return JsonResponse(report)



def _resolve_backup_company(request):
    from django.core.exceptions import PermissionDenied
    from accounts.models import UserProfile
    from apps.platform.identity.models import TenantMembership

    is_owner = getattr(request.user, "is_superuser", False) or TenantMembership.objects.filter(
        user=request.user,
        is_active=True,
        is_owner=True,
    ).exists()
    if not is_owner:
        raise PermissionDenied("Company owner access required.")

    profile = UserProfile.objects.filter(user=request.user).select_related("company").first()
    company = getattr(profile, "company", None)
    if not company:
        raise PermissionDenied("Company owner access required.")
    return company


@login_required
def company_backup_view(request):
    from core_settings.models import CompanyBackupAuditLog
    company = _resolve_backup_company(request)
    try:
        audit_logs = list(CompanyBackupAuditLog.objects.filter(company=company).select_related("user")[:20])
    except Exception:
        audit_logs = []
    return render(
        request,
        "core_settings/backup_restore.html",
        {"company": company, "audit_logs": audit_logs, "company_settings_role": "owner"},
    )


@login_required
def company_backup_export(request):
    import os
    from django.http import FileResponse
    from django.utils import timezone
    from core_settings.backup_service import build_company_backup_archive

    company = _resolve_backup_company(request)
    if request.method != "POST":
        return redirect("core_settings:company_backup")

    tmp_path, manifest, checksum, size = build_company_backup_archive(company, request.user)
    ts = timezone.now().strftime("%Y%m%d_%H%M%S")
    filename = f"billentra_backup_{company.id}_{ts}.zip"

    class _TempZipFile:
        def __init__(self, path):
            self._path = path
            self._fh = open(path, "rb")

        def read(self, *args, **kwargs):
            return self._fh.read(*args, **kwargs)

        def close(self):
            try:
                self._fh.close()
            finally:
                if os.path.exists(self._path):
                    os.remove(self._path)

    response = FileResponse(_TempZipFile(tmp_path), content_type="application/zip")
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    return response


@login_required
def company_backup_restore(request):
    from django.contrib import messages
    from core_settings.backup_service import restore_company_backup_archive

    company = _resolve_backup_company(request)
    if request.method != "POST":
        return redirect("core_settings:company_backup")

    if request.POST.get("confirm_restore") != "1":
        messages.error(request, "Explicit restore confirmation is required.")
        return redirect("core_settings:company_backup")

    uploaded = request.FILES.get("backup_file")
    if not uploaded:
        messages.error(request, "Please select a backup ZIP file.")
        return redirect("core_settings:company_backup")

    res = restore_company_backup_archive(uploaded, company, request.user)
    if res.get("ok"):
        messages.success(request, "Company backup restored successfully.")
    else:
        messages.error(request, res.get("error", "Restore failed."))
    return redirect("core_settings:company_backup")
