"""
Company Management Center views.
Handles Company Overview, Profile, Settings, Branches, Users, Roles & Permissions,
Reports, and Subscription & Entitlements with strict multi-company plan enforcement.
"""
from __future__ import annotations

import json
import logging
import uuid
from decimal import Decimal
from typing import Any, Dict, List, Optional, Tuple

from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.db.models import Count, Q
from django.http import HttpRequest, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_http_methods, require_POST

from apps.platform.identity.models import (
    AuditLog,
    Branch,
    Company,
    EnterprisePermission,
    EnterpriseRole,
    RolePermission,
    Tenant,
    TenantMembership,
)
from billing.models import Plan, PlanPermissions, Subscription
from core_settings.models import CompanySettings, TeamSupportTenantMapping

logger = logging.getLogger(__name__)
User = get_user_model()


def get_user_company_context(user: Any, requested_company_id: Optional[str] = None) -> Tuple[Optional[Tenant], Optional[Company], Optional[TenantMembership], List[Company]]:
    """
    Resolves the authoritative tenant, company, membership, and allowed companies for the user.
    Preserves strict multi-company tenancy boundaries.
    """
    if getattr(user, "is_superuser", False):
        all_companies = list(Company.objects.filter(is_active=True).select_related("tenant").order_by("name"))
        if not all_companies:
            return None, None, None, []
        current_company = None
        if requested_company_id:
            try:
                current_company = Company.objects.filter(id=requested_company_id, is_active=True).select_related("tenant").first()
            except Exception:
                pass
        if not current_company:
            current_company = all_companies[0]
        tenant = current_company.tenant
        membership = TenantMembership.objects.filter(user=user, tenant=tenant, company=current_company, is_active=True).first()
        return tenant, current_company, membership, all_companies

    # Normal user or staff
    memberships = TenantMembership.objects.filter(
        user=user,
        is_active=True,
        tenant__status=Tenant.Status.ACTIVE,
    ).select_related("tenant", "company", "branch")

    if not memberships.exists():
        # Fallback to CRM CompanySettings if linked via UserProfile
        return None, None, None, []

    company_ids = [m.company_id for m in memberships if m.company_id]
    allowed_companies = list(Company.objects.filter(tenant=memberships.first().tenant, is_active=True).select_related("tenant").order_by("name"))

    current_company = None
    if requested_company_id:
        try:
            current_company = next((c for c in allowed_companies if str(c.id) == str(requested_company_id)), None)
        except Exception:
            pass
    if not current_company and allowed_companies:
        # Check if user has an active membership pointing to one of them
        first_mem_comp = next((c for c in allowed_companies if any(m.company_id == c.id for m in memberships)), None)
        current_company = first_mem_comp or allowed_companies[0]

    tenant = current_company.tenant if current_company else (memberships.first().tenant if memberships.first() else None)
    current_membership = next((m for m in memberships if m.company_id == (current_company.id if current_company else None)), memberships.first())

    return tenant, current_company, current_membership, allowed_companies


def get_plan_company_quota(user: Any) -> Dict[str, Any]:
    """
    Determines single-company vs multi-company quota according to the user's active Subscription.
    """
    sub = Subscription.objects.filter(user=user, status="active").select_related("plan").first()
    plan_slug = (sub.plan.slug or "").lower() if sub and sub.plan else "free-plan"
    plan_name = sub.plan.name if sub and sub.plan else "Free Plan"

    # Multi-company allowed only for Growth or Enterprise tiers
    is_multi_allowed = ("enterprise" in plan_slug) or ("growth" in plan_slug)
    max_companies = 10 if "enterprise" in plan_slug else (3 if "growth" in plan_slug else 1)

    return {
        "subscription": sub,
        "plan_name": plan_name,
        "plan_slug": plan_slug,
        "allow_multi_company": is_multi_allowed,
        "max_companies": max_companies,
    }


def record_company_audit(user: Any, tenant: Optional[Tenant], action: str, object_type: str, object_id: str, before: Dict, after: Dict, request: HttpRequest):
    """
    Records an immutable audit trail entry in platform_identity.AuditLog.
    """
    try:
        ip = request.META.get("REMOTE_ADDR", "127.0.0.1")
        ua = request.META.get("HTTP_USER_AGENT", "")[:255]
        AuditLog.objects.create(
            tenant=tenant,
            user=user if user.is_authenticated else None,
            action=action,
            actor_ip=ip,
            user_agent=ua,
            object_type=object_type,
            object_id=str(object_id),
            before=before or {},
            after=after or {},
            metadata={"source": "CompanyManagementCenter"},
        )
    except Exception as e:
        logger.warning(f"Failed to record company audit log: {e}")


# ==============================================================================
# 1. Company Overview
# ==============================================================================
def _get_company_settings_role(user: Any, membership: Optional[TenantMembership]) -> str:
    """Resolve effective Company Settings role: 'owner', 'manager', 'accountant', or 'restricted'."""
    if getattr(user, "is_superuser", False) or getattr(membership, "is_owner", False):
        return "owner"
    role = (getattr(user, "role", None) or "").strip().lower()
    if role == "manager":
        return "manager"
    if role == "accountant":
        return "accountant"
    return "restricted"


def _require_company_settings_access(
    request: HttpRequest,
    membership: Optional[TenantMembership],
    allowed_roles: Tuple[str, ...],
    message: str = "You do not have permission to access this Company Settings page.",
) -> str:
    role = _get_company_settings_role(request.user, membership)
    if role not in allowed_roles:
        raise PermissionDenied(message)
    return role


@login_required
def company_overview_view(request: HttpRequest) -> HttpResponse:
    """
    Company Overview KPI dashboard, multi-company switcher, branch counts,
    active user counts, and direct action shortcuts.
    """
    target_comp = request.GET.get("company_id")
    tenant, company, membership, allowed_companies = get_user_company_context(request.user, target_comp)
    company_settings_role = _require_company_settings_access(request, membership, ("owner", "manager"))
    quota = get_plan_company_quota(request.user)

    branches_count = Branch.objects.filter(company=company, is_active=True).count() if company else 0
    users_count = TenantMembership.objects.filter(company=company, is_active=True).count() if company else 0
    roles_count = EnterpriseRole.objects.filter(tenant=tenant, is_active=True).count() if tenant else 0

    # CRM Settings snapshot if mapped
    mapping = TeamSupportTenantMapping.objects.filter(platform_company=company).select_related("crm_company").first() if company else None
    crm_company = mapping.crm_company if mapping else CompanySettings.objects.first()

    recent_branches = Branch.objects.filter(company=company, is_active=True).order_by("-created_at")[:5] if company else []
    recent_users = TenantMembership.objects.filter(company=company, is_active=True).select_related("user").order_by("-created_at")[:5] if company else []

    context = {
        "tenant": tenant,
        "company": company,
        "membership": membership,
        "allowed_companies": allowed_companies,
        "total_companies_count": len(allowed_companies),
        "quota": quota,
        "branches_count": branches_count,
        "users_count": users_count,
        "roles_count": roles_count,
        "crm_company": crm_company,
        "mapping": mapping,
        "recent_branches": recent_branches,
        "recent_users": recent_users,
        "is_owner_or_admin": company_settings_role == "owner",
        "company_settings_role": company_settings_role,
    }
    return render(request, "company/overview.html", context)


# ==============================================================================
# 2. Company Profile
# ==============================================================================
@login_required
def company_profile_view(request: HttpRequest) -> HttpResponse:
    """
    View and edit company registration, legal name, GST number, and contact info.
    """
    target_comp = request.GET.get("company_id")
    tenant, company, membership, allowed_companies = get_user_company_context(request.user, target_comp)
    company_settings_role = _require_company_settings_access(request, membership, ("owner",))
    is_authorized = company_settings_role == "owner"

    mapping = TeamSupportTenantMapping.objects.filter(platform_company=company).select_related("crm_company").first() if company else None
    crm_company = mapping.crm_company if mapping else CompanySettings.objects.first()

    if request.method == "POST":
        if not is_authorized:
            raise PermissionDenied("You do not have permission to modify company profile details.")

        c_name = request.POST.get("name", "").strip()
        c_legal = request.POST.get("legal_name", "").strip()
        c_gst = request.POST.get("gst_number", "").strip().upper()

        if not c_name:
            messages.error(request, "Company name is required.")
        elif not company:
            messages.error(request, "No active company selected to update.")
        else:
            before_data = {"name": company.name, "legal_name": company.legal_name, "gst_number": company.gst_number}
            company.name = c_name
            company.legal_name = c_legal
            company.gst_number = c_gst
            company.save(update_fields=["name", "legal_name", "gst_number", "updated_at"])

            # Also sync CRM company settings if mapped
            if crm_company:
                crm_company.company_name = c_name
                crm_phone = request.POST.get("phone", "").strip()
                crm_email = request.POST.get("email", "").strip()
                if crm_phone:
                    crm_company.mobile = crm_phone
                if crm_email:
                    crm_company.email = crm_email
                crm_company.save()

            after_data = {"name": company.name, "legal_name": company.legal_name, "gst_number": company.gst_number}
            record_company_audit(request.user, tenant, "UPDATE", "Company", company.id, before_data, after_data, request)
            messages.success(request, f"Company profile '{company.name}' successfully updated.")
            return redirect(f"{reverse('company:profile')}?company_id={company.id}")

    branches_cnt = Branch.objects.filter(company=company).count() if company else 0
    users_cnt = TenantMembership.objects.filter(company=company, is_active=True).count() if company else 0
    gst_configured = bool(company and company.gst_number)
    has_logo = bool(crm_company and getattr(crm_company, "logo", None))

    kpis = {
        "branches_count": branches_cnt,
        "users_count": users_cnt,
        "gst_configured": "Configured" if gst_configured else "Not Set",
        "branding_status": "Verified" if has_logo else "Default Logo",
        "total_companies": len(allowed_companies),
    }

    context = {
        "tenant": tenant,
        "company": company,
        "membership": membership,
        "allowed_companies": allowed_companies,
        "crm_company": crm_company,
        "mapping": mapping,
        "is_authorized": is_authorized,
        "company_settings_role": company_settings_role,
        "kpis": kpis,
    }
    return render(request, "company/profile.html", context)


# ==============================================================================
# 3. Create Company (Multi-Company Plan Enforced)
# ==============================================================================
@login_required
@require_http_methods(["GET", "POST"])
def company_create_view(request: HttpRequest) -> HttpResponse:
    """
    Creates a new company within the user's active tenant, strictly validated against plan quota.
    """
    tenant, _, membership, allowed_companies = get_user_company_context(request.user)
    quota = get_plan_company_quota(request.user)

    is_superuser = getattr(request.user, "is_superuser", False)
    if not is_superuser and not getattr(membership, "is_owner", False):
        raise PermissionDenied("Only account owners or administrators can create new companies.")

    current_count = Company.objects.filter(tenant=tenant, is_active=True).count() if tenant else 0
    if not is_superuser and current_count >= quota["max_companies"]:
        messages.error(
            request,
            f"Your current subscription '{quota['plan_name']}' permits up to {quota['max_companies']} company/companies. "
            f"You currently have {current_count}. Please upgrade to Growth or Enterprise to add more companies."
        )
        return redirect("company:overview")

    if request.method == "POST":
        name = request.POST.get("name", "").strip()
        legal_name = request.POST.get("legal_name", "").strip()
        gst_number = request.POST.get("gst_number", "").strip().upper()

        if not name:
            messages.error(request, "Company name is required.")
        else:
            with transaction.atomic():
                if not tenant:
                    tenant = Tenant.objects.create(
                        name=f"{name} Organization",
                        slug=f"{name.lower().replace(' ', '-')}-{uuid.uuid4().hex[:6]}",
                        owner=request.user,
                        status=Tenant.Status.ACTIVE,
                    )

                new_company = Company.objects.create(
                    tenant=tenant,
                    name=name,
                    legal_name=legal_name,
                    gst_number=gst_number,
                    is_active=True,
                )

                # Create default main branch with unique code per tenant
                branch_code_base = f"{name[:3].upper()}-HQ"
                branch_code = branch_code_base
                counter = 1
                while Branch.objects.filter(tenant=tenant, code=branch_code).exists():
                    branch_code = f"{branch_code_base}-{uuid.uuid4().hex[:4].upper()}"

                default_branch = Branch.objects.create(
                    tenant=tenant,
                    company=new_company,
                    name="Main Branch",
                    code=branch_code,
                    is_active=True,
                )

                # Ensure tenant membership exists for user
                membership, created = TenantMembership.objects.get_or_create(
                    tenant=tenant,
                    user=request.user,
                    defaults={
                        "company": new_company,
                        "branch": default_branch,
                        "is_owner": True,
                        "is_active": True,
                    }
                )
                if not created and not membership.company:
                    membership.company = new_company
                    membership.branch = default_branch
                    membership.save(update_fields=["company", "branch", "updated_at"])

                record_company_audit(request.user, tenant, "CREATE", "Company", new_company.id, {}, {"name": new_company.name}, request)

            messages.success(request, f"New company '{new_company.name}' created successfully with Main Branch.")
            return redirect(f"{reverse('company:overview')}?company_id={new_company.id}")

    context = {
        "tenant": tenant,
        "quota": quota,
        "current_count": current_count,
    }
    return render(request, "company/create.html", context)


# ==============================================================================
# 4. Branches / Locations
# ==============================================================================
@login_required
def company_branches_view(request: HttpRequest) -> HttpResponse:
    """
    Lists and manages branches/locations for the selected company.
    """
    target_comp = request.GET.get("company_id")
    tenant, company, membership, allowed_companies = get_user_company_context(request.user, target_comp)
    company_settings_role = _require_company_settings_access(request, membership, ("owner", "manager"))
    is_authorized = company_settings_role == "owner"

    if request.method == "POST":
        if not is_authorized:
            raise PermissionDenied("You do not have permission to manage branches.")

        action = request.POST.get("action", "create")
        if action == "create":
            b_name = request.POST.get("name", "").strip()
            b_code = request.POST.get("code", "").strip().upper()
            b_address = request.POST.get("address", "").strip()

            if not b_name:
                messages.error(request, "Branch name is required.")
            elif not company:
                messages.error(request, "Active company required to add a branch.")
            else:
                final_code = b_code or f"BR-{uuid.uuid4().hex[:4].upper()}"
                while Branch.objects.filter(tenant=tenant, code=final_code).exists():
                    final_code = f"{b_code or 'BR'}-{uuid.uuid4().hex[:4].upper()}"

                branch = Branch.objects.create(
                    tenant=tenant,
                    company=company,
                    name=b_name,
                    code=final_code,
                    address=b_address,
                    is_active=True,
                )
                record_company_audit(request.user, tenant, "CREATE", "Branch", branch.id, {}, {"name": branch.name}, request)
                messages.success(request, f"Branch '{branch.name}' created successfully.")
                return redirect(f"{reverse('company:branches')}?company_id={company.id}")

        elif action == "toggle_status":
            branch_id = request.POST.get("branch_id")
            branch = get_object_or_404(Branch, id=branch_id, company=company)
            branch.is_active = not branch.is_active
            branch.save(update_fields=["is_active", "updated_at"])
            status_label = "activated" if branch.is_active else "deactivated"
            record_company_audit(request.user, tenant, "TOGGLE", "Branch", branch.id, {}, {"is_active": branch.is_active}, request)
            messages.success(request, f"Branch '{branch.name}' has been {status_label}.")
            return redirect(f"{reverse('company:branches')}?company_id={company.id}")

    branches = Branch.objects.filter(company=company).order_by("-is_active", "name") if company else []

    total_branches_cnt = len(branches) if isinstance(branches, list) else branches.count()
    active_branches_cnt = sum(1 for b in branches if b.is_active)
    inactive_branches_cnt = total_branches_cnt - active_branches_cnt
    users_assigned_cnt = TenantMembership.objects.filter(company=company, branch__isnull=False).count() if company else 0

    kpis = {
        "total_branches": total_branches_cnt,
        "active_branches": active_branches_cnt,
        "inactive_branches": inactive_branches_cnt,
        "users_assigned": users_assigned_cnt,
    }

    from core_settings.branch_rbac import ROLE_DEFAULTS, get_effective_permissions
    from core_settings.models import BranchRoleAssignment
    from django.contrib.auth import get_user_model

    if request.method == "POST" and is_authorized:
        post_action = (request.POST.get("action") or "").strip()
        if post_action == "assign_branch_user":
            uid = request.POST.get("user_id")
            bid = request.POST.get("branch_id")
            role = (request.POST.get("role") or "staff").strip().lower()
            if role not in ROLE_DEFAULTS:
                role = "staff"
            if uid and bid:
                BranchRoleAssignment.objects.update_or_create(
                    user_id=int(uid),
                    branch_id=str(bid),
                    defaults={"role": role},
                )
                record_company_audit(
                    request.user, tenant, "assign_branch_user", "BranchRoleAssignment",
                    f"{uid}:{bid}", {}, {"role": role}, request
                )
                messages.success(request, "Branch user role assignment saved.")
            return redirect(request.path)
        elif post_action == "revoke_branch_user":
            assign_id = request.POST.get("assignment_id")
            if assign_id:
                BranchRoleAssignment.objects.filter(id=int(assign_id)).delete()
                record_company_audit(
                    request.user, tenant, "revoke_branch_user", "BranchRoleAssignment",
                    str(assign_id), {}, {}, request
                )
                messages.success(request, "Branch user assignment revoked.")
            return redirect(request.path)

    branch_ids = [str(b.id) for b in branches] if branches else []
    branch_assignments = list(
        BranchRoleAssignment.objects.filter(branch_id__in=branch_ids).select_related("user").order_by("branch_id", "user__username")
    ) if branch_ids else list(BranchRoleAssignment.objects.select_related("user").order_by("branch_id", "user__username")[:25])
    for ba in branch_assignments:
        ba.effective_perms = sorted(get_effective_permissions(ba.role, ba.custom_permissions))
    assignable_users = list(get_user_model().objects.filter(is_active=True).order_by("username")[:100])

    context = {
        "tenant": tenant,
        "company": company,
        "membership": membership,
        "allowed_companies": allowed_companies,
        "branches": branches,
        "is_authorized": is_authorized,
        "company_settings_role": company_settings_role,
        "kpis": kpis,
        "branch_assignments": branch_assignments,
        "assignable_users": assignable_users,
        "rbac_roles": list(ROLE_DEFAULTS.keys()),
    }
    return render(request, "company/branches.html", context)


# ==============================================================================
# 5. Company Users
# ==============================================================================
@login_required
def company_users_view(request: HttpRequest) -> HttpResponse:
    """
    Company-scoped user directory, branch assignments, and membership management.
    """
    target_comp = request.GET.get("company_id")
    tenant, company, membership, allowed_companies = get_user_company_context(request.user, target_comp)
    company_settings_role = _require_company_settings_access(request, membership, ("owner",))
    is_authorized = company_settings_role == "owner"

    memberships = TenantMembership.objects.filter(
        company=company,
    ).select_related("user", "branch").order_by("-is_owner", "-is_active", "user__username") if company else []

    branches = Branch.objects.filter(company=company, is_active=True).order_by("name") if company else []

    if request.method == "POST":
        if not is_authorized:
            raise PermissionDenied("You do not have permission to manage company users.")

        action = request.POST.get("action")
        if action == "assign_branch":
            membership_id = request.POST.get("membership_id")
            branch_id = request.POST.get("branch_id")
            mem = get_object_or_404(TenantMembership, id=membership_id, company=company)
            branch = Branch.objects.filter(id=branch_id, company=company).first() if branch_id else None
            mem.branch = branch
            mem.save(update_fields=["branch", "updated_at"])
            messages.success(request, f"Branch updated for user {mem.user.username}.")
            return redirect(f"{reverse('company:users')}?company_id={company.id}")

        elif action == "toggle_active":
            membership_id = request.POST.get("membership_id")
            mem = get_object_or_404(TenantMembership, id=membership_id, company=company)
            if mem.is_owner and request.user == mem.user:
                messages.error(request, "You cannot deactivate your own ownership membership.")
            else:
                mem.is_active = not mem.is_active
                mem.save(update_fields=["is_active", "updated_at"])
                st = "activated" if mem.is_active else "deactivated"
                messages.success(request, f"User {mem.user.username} {st} for {company.name}.")
            return redirect(f"{reverse('company:users')}?company_id={company.id}")

    total_memberships_cnt = len(memberships)
    active_members_cnt = sum(1 for m in memberships if m.is_active)
    owners_admins_cnt = sum(1 for m in memberships if m.is_owner or getattr(m.user, "is_superuser", False) or getattr(m.user, "is_staff", False))
    branch_assigned_cnt = sum(1 for m in memberships if m.branch is not None)

    kpis = {
        "total_members": total_memberships_cnt,
        "active_members": active_members_cnt,
        "owners_admins": owners_admins_cnt,
        "branch_assigned": branch_assigned_cnt,
    }

    context = {
        "tenant": tenant,
        "company": company,
        "membership": membership,
        "allowed_companies": allowed_companies,
        "memberships": memberships,
        "branches": branches,
        "is_authorized": is_authorized,
        "company_settings_role": company_settings_role,
        "kpis": kpis,
    }
    return render(request, "company/users.html", context)


# ==============================================================================
# 6. Roles & Permissions
# ==============================================================================
@login_required
def company_roles_view(request: HttpRequest) -> HttpResponse:
    """
    Company & Tenant scoped RBAC overview, EnterpriseRole display, and access definitions.
    """
    target_comp = request.GET.get("company_id")
    tenant, company, membership, allowed_companies = get_user_company_context(request.user, target_comp)
    company_settings_role = _require_company_settings_access(request, membership, ("owner",))
    is_authorized = company_settings_role == "owner"

    roles = EnterpriseRole.objects.filter(tenant=tenant).order_by("name") if tenant else []
    permissions = EnterprisePermission.objects.filter(tenant=tenant).order_by("key") if tenant else []

    if request.method == "POST":
        if not is_authorized:
            raise PermissionDenied("You do not have permission to manage roles and permissions.")

        if (request.POST.get("action") or "").strip() == "edit_role":
            role_id = request.POST.get("role_id")
            role_obj = EnterpriseRole.objects.filter(id=role_id, tenant=tenant).first() if (tenant and role_id) else None
            if not role_obj:
                messages.error(request, "Invalid or unauthorized role selected.")
            else:
                new_name = (request.POST.get("name") or "").strip()
                new_desc = (request.POST.get("description") or "").strip()
                if not new_name:
                    messages.error(request, "Role name is required.")
                else:
                    role_obj.name = new_name
                    role_obj.description = new_desc
                    role_obj.save(update_fields=["name", "description"])
                    raw_perm_ids = [int(p) for p in request.POST.getlist("permission_ids") if str(p).isdigit()]
                    if hasattr(role_obj, "permissions"):
                        valid_perms = EnterprisePermission.objects.filter(tenant=tenant, id__in=raw_perm_ids)
                        role_obj.permissions.set(valid_perms)
                    record_company_audit(request.user, tenant, "UPDATE", "EnterpriseRole", role_obj.id, {}, {"name": role_obj.name}, request)
                    messages.success(request, f"Enterprise Role '{role_obj.name}' updated.")
                    return redirect(f"{reverse('company:roles')}?company_id={company.id if company else ''}")

        r_name = request.POST.get("name", "").strip()
        r_key = request.POST.get("key", "").strip().lower()
        r_desc = request.POST.get("description", "").strip()

        if not r_name or not r_key:
            messages.error(request, "Role name and unique key are required.")
        elif not tenant:
            messages.error(request, "Active tenant required to define enterprise roles.")
        elif EnterpriseRole.objects.filter(tenant=tenant, key=r_key).exists():
            messages.error(request, f"Role with key '{r_key}' already exists in this organization.")
        else:
            role = EnterpriseRole.objects.create(
                tenant=tenant,
                name=r_name,
                key=r_key,
                description=r_desc,
                is_active=True,
            )
            record_company_audit(request.user, tenant, "CREATE", "EnterpriseRole", role.id, {}, {"name": role.name}, request)
            messages.success(request, f"Enterprise Role '{role.name}' created.")
            return redirect(f"{reverse('company:roles')}?company_id={company.id if company else ''}")

    total_roles_cnt = len(roles)
    active_roles_cnt = sum(1 for r in roles if r.is_active)
    total_perms_cnt = len(permissions)
    active_perms_cnt = sum(1 for p in permissions if p.is_active)

    kpis = {
        "total_roles": total_roles_cnt,
        "active_roles": active_roles_cnt,
        "total_permissions": total_perms_cnt,
        "active_permissions": active_perms_cnt,
    }

    context = {
        "tenant": tenant,
        "company": company,
        "membership": membership,
        "allowed_companies": allowed_companies,
        "roles": roles,
        "permissions": permissions,
        "is_authorized": is_authorized,
        "company_settings_role": company_settings_role,
        "kpis": kpis,
    }
    return render(request, "company/roles.html", context)


# ==============================================================================
# 7. Company Reports Hub
# ==============================================================================
@login_required
def company_reports_view(request: HttpRequest) -> HttpResponse:
    """
    Consolidated Company Reports hub linking authoritative financial, audit,
    and operational reports scoped to the company context.
    """
    target_comp = request.GET.get("company_id")
    tenant, company, membership, allowed_companies = get_user_company_context(request.user, target_comp)
    company_settings_role = _require_company_settings_access(request, membership, ("owner", "accountant"))

    # Compile authoritative reports catalogue
    report_items = [
        {
            "title": "Roj Namcha (Daily Register)",
            "description": "Consolidated daily register across cash, bank, and online channels with KPI metrics.",
            "url": reverse("reports:roj_namcha"),
            "icon": "bi-journal-check",
            "category": "Operational",
        },
        {
            "title": "Bank Book",
            "description": "Bank account transactions, deposits, withdrawals, and verified running balances.",
            "url": reverse("reports:bank_book"),
            "icon": "bi-bank",
            "category": "Financial",
        },
        {
            "title": "Receipt Report",
            "description": "All customer receipts and collections against invoices with payment mode details.",
            "url": reverse("reports:receipt_report"),
            "icon": "bi-receipt",
            "category": "Collections",
        },
        {
            "title": "Scheduled Report Delivery",
            "description": "Automated reconciliation and multichannel dispatch (Email & WhatsApp) with PDF and Excel statements.",
            "url": reverse("reports:scheduled_delivery_list"),
            "icon": "bi-calendar2-check",
            "category": "Automation",
        },
        {
            "title": "Trial Balance (ERP)",
            "description": "General ledger debit/credit balances across all chart of accounts.",
            "url": reverse("reports:erp_trial_balance"),
            "icon": "bi-bar-chart-line",
            "category": "Financial",
        },
        {
            "title": "Balance Sheet (ERP)",
            "description": "Comprehensive statement of company assets, liabilities, and equity.",
            "url": reverse("reports:erp_balance_sheet"),
            "icon": "bi-journal-check",
            "category": "Financial",
        },
        {
            "title": "Profit & Loss Statement",
            "description": "Summary of revenues, costs, and net income during the accounting period.",
            "url": reverse("reports:erp_profit_loss"),
            "icon": "bi-graph-up-arrow",
            "category": "Financial",
        },
        {
            "title": "Audit Trail & Activity Log",
            "description": "Immutable log of changes, logins, and administrative actions.",
            "url": reverse("reports:audit_trail"),
            "icon": "bi-shield-check",
            "category": "Compliance",
        },
        {
            "title": "GST Summary & Tax Reports",
            "description": "Output GST, Input Tax Credit (ITC), and monthly tax liability reports.",
            "url": reverse("reports:gst_report"),
            "icon": "bi-receipt-cutoff",
            "category": "Tax & Regulatory",
        },
        {
            "title": "Executive MIS Report",
            "description": "High-level management information system summary of performance indicators.",
            "url": reverse("reports:mis_report"),
            "icon": "bi-file-bar-graph",
            "category": "Executive",
        },
    ]

    total_reports_cnt = len(report_items)
    categories_cnt = len(set(r.get("category") for r in report_items))
    financial_reports_cnt = sum(1 for r in report_items if r.get("category") == "Financial")
    operational_reports_cnt = sum(1 for r in report_items if r.get("category") in ["Operational", "Collections", "Automation", "Executive"])

    kpis = {
        "total_reports": total_reports_cnt,
        "categories_count": categories_cnt,
        "financial_reports": financial_reports_cnt,
        "operational_reports": operational_reports_cnt,
    }

    context = {
        "tenant": tenant,
        "company": company,
        "membership": membership,
        "allowed_companies": allowed_companies,
        "reports": report_items,
        "kpis": kpis,
        "company_settings_role": company_settings_role,
    }
    return render(request, "company/reports.html", context)


# ==============================================================================
# 8. Subscription & Feature Entitlements
# ==============================================================================
@login_required
def company_subscriptions_view(request: HttpRequest) -> HttpResponse:
    """
    Displays current company plan, quota consumption, multi-company entitlements,
    and available plan upgrades.
    """
    target_comp = request.GET.get("company_id")
    tenant, company, membership, allowed_companies = get_user_company_context(request.user, target_comp)
    quota = get_plan_company_quota(request.user)

    current_companies_count = Company.objects.filter(tenant=tenant, is_active=True).count() if tenant else 1
    current_branches_count = Branch.objects.filter(company=company, is_active=True).count() if company else 0
    current_users_count = TenantMembership.objects.filter(company=company, is_active=True).count() if company else 0

    all_plans = Plan.objects.filter(active=True).order_by("price")

    context = {
        "tenant": tenant,
        "company": company,
        "membership": membership,
        "allowed_companies": allowed_companies,
        "quota": quota,
        "current_companies_count": current_companies_count,
        "current_branches_count": current_branches_count,
        "current_users_count": current_users_count,
        "plans": all_plans,
    }
    return render(request, "company/subscriptions.html", context)


# ==============================================================================
# DYNAMIC MULTI-TENANT PAYMENT GATEWAY MANAGER (STEP 54)
# ==============================================================================
@login_required
def payment_gateways_list_view(request: HttpRequest) -> HttpResponse:
    """
    Renders provider cards for Razorpay, PhonePe, Paytm, PayU, and Cashfree.
    Tenant-scoped: business users manage their own merchant accounts.
    """
    target_comp = request.GET.get("company_id")
    tenant, company, membership, allowed_companies = get_user_company_context(request.user, target_comp)
    if not tenant:
        messages.error(request, "Active tenant required to manage payment gateways.")
        return redirect("company:overview")

    from payments.models import TenantPaymentGatewayConfig
    from payments.services.gateway_manager import (
        get_provider_signup_url,
        test_gateway_connection,
    )
    from payments.services.crypto import mask_secret, decrypt_gateway_credentials

    providers_meta = [
        ("razorpay", "Razorpay", "Cards, UPI, Netbanking, Wallets"),
        ("phonepe", "PhonePe", "Direct UPI Intent & Dynamic QR"),
        ("paytm", "Paytm", "Paytm Payments Gateway & All-in-One SDK"),
        ("payu", "PayU", "Checkout Seamless, Cards & Netbanking"),
        ("cashfree", "Cashfree", "Auto-collect, QR, Cards & UPI"),
    ]

    host = request.get_host()
    scheme = "https" if request.is_secure() else "http"

    providers_data = []
    for prov_key, prov_name, prov_subtitle in providers_meta:
        test_cfg = TenantPaymentGatewayConfig.objects.filter(
            tenant=tenant, provider=prov_key, environment=TenantPaymentGatewayConfig.Environment.TEST
        ).first()
        live_cfg = TenantPaymentGatewayConfig.objects.filter(
            tenant=tenant, provider=prov_key, environment=TenantPaymentGatewayConfig.Environment.LIVE
        ).first()

        is_connected = bool((test_cfg and test_cfg.is_active) or (live_cfg and live_cfg.is_active))
        active_mode = "live" if ((live_cfg and live_cfg.is_live_selected) or (test_cfg and test_cfg.is_live_selected)) else "test"

        wh_token = (live_cfg.webhook_token if live_cfg else None) or (test_cfg.webhook_token if test_cfg else None)
        webhook_url = f"{scheme}://{host}/api/v1/payments/gateway/webhook/{wh_token}/" if wh_token else ""

        providers_data.append({
            "provider": prov_key,
            "name": prov_name,
            "subtitle": prov_subtitle,
            "is_connected": is_connected,
            "active_mode": active_mode,
            "test_configured": bool(test_cfg and test_cfg.is_active),
            "test_key_masked": test_cfg.key_display if test_cfg else "",
            "live_configured": bool(live_cfg and live_cfg.is_active),
            "live_key_masked": live_cfg.key_display if live_cfg else "",
            "last_test_status": (live_cfg.last_test_status if active_mode == "live" and live_cfg else (test_cfg.last_test_status if test_cfg else "untested")),
            "webhook_url": webhook_url,
            "signup_url": get_provider_signup_url(prov_key),
        })

    total_gateways = len(providers_data)
    connected_gateways = sum(1 for p in providers_data if p["is_connected"])
    live_gateways = sum(1 for p in providers_data if p["is_connected"] and p["active_mode"] == "live")
    test_mode_gateways = sum(1 for p in providers_data if p["is_connected"] and p["active_mode"] == "test")

    kpis = {
        "total_providers": total_gateways,
        "connected_gateways": connected_gateways,
        "live_gateways": live_gateways,
        "test_gateways": test_mode_gateways,
    }

    context = {
        "tenant": tenant,
        "company": company,
        "membership": membership,
        "allowed_companies": allowed_companies,
        "providers_data": providers_data,
        "kpis": kpis,
    }
    return render(request, "company/payment_gateways/list.html", context)


@login_required
def payment_gateway_configure_view(request: HttpRequest, provider: str) -> HttpResponse:
    """
    Configure independent TEST and LIVE credentials for a provider.
    Never exposes raw secrets; preserves existing secrets on blank submit.
    """
    target_comp = request.GET.get("company_id")
    tenant, company, membership, allowed_companies = get_user_company_context(request.user, target_comp)
    if not tenant:
        messages.error(request, "Active tenant required.")
        return redirect("company:overview")

    from payments.models import TenantPaymentGatewayConfig
    from payments.services.gateway_manager import get_provider_signup_url
    from payments.services.crypto import (
        decrypt_gateway_credentials,
        encrypt_gateway_credentials,
        mask_secret,
    )

    valid_providers = [c[0] for c in TenantPaymentGatewayConfig.Provider.choices]
    if provider not in valid_providers:
        messages.error(request, f"Unknown payment provider '{provider}'.")
        return redirect("company:payment_gateways")

    test_cfg, _ = TenantPaymentGatewayConfig.objects.get_or_create(
        tenant=tenant,
        provider=provider,
        environment=TenantPaymentGatewayConfig.Environment.TEST,
    )
    live_cfg, _ = TenantPaymentGatewayConfig.objects.get_or_create(
        tenant=tenant,
        provider=provider,
        environment=TenantPaymentGatewayConfig.Environment.LIVE,
    )

    test_creds_raw = decrypt_gateway_credentials(test_cfg.encrypted_credentials) if test_cfg.encrypted_credentials else {}
    live_creds_raw = decrypt_gateway_credentials(live_cfg.encrypted_credentials) if live_cfg.encrypted_credentials else {}

    if request.method == "POST":
        active_mode = request.POST.get("active_mode", "test").strip().lower()
        is_live_selected = active_mode == "live"

        # Update test creds
        new_test_creds = dict(test_creds_raw)
        new_live_creds = dict(live_creds_raw)

        if provider == "razorpay":
            if request.POST.get("test_key_id"):
                new_test_creds["key_id"] = request.POST.get("test_key_id").strip()
            if request.POST.get("test_key_secret"):
                new_test_creds["key_secret"] = request.POST.get("test_key_secret").strip()
            if request.POST.get("test_webhook_secret"):
                new_test_creds["webhook_secret"] = request.POST.get("test_webhook_secret").strip()

            if request.POST.get("live_key_id"):
                new_live_creds["key_id"] = request.POST.get("live_key_id").strip()
            if request.POST.get("live_key_secret"):
                new_live_creds["key_secret"] = request.POST.get("live_key_secret").strip()
            if request.POST.get("live_webhook_secret"):
                new_live_creds["webhook_secret"] = request.POST.get("live_webhook_secret").strip()

        elif provider == "phonepe":
            if request.POST.get("test_merchant_id"):
                new_test_creds["merchant_id"] = request.POST.get("test_merchant_id").strip()
            if request.POST.get("test_salt_key"):
                new_test_creds["salt_key"] = request.POST.get("test_salt_key").strip()
            if request.POST.get("test_salt_index"):
                new_test_creds["salt_index"] = request.POST.get("test_salt_index").strip()

            if request.POST.get("live_merchant_id"):
                new_live_creds["merchant_id"] = request.POST.get("live_merchant_id").strip()
            if request.POST.get("live_salt_key"):
                new_live_creds["salt_key"] = request.POST.get("live_salt_key").strip()
            if request.POST.get("live_salt_index"):
                new_live_creds["salt_index"] = request.POST.get("live_salt_index").strip()

        elif provider == "paytm":
            if request.POST.get("test_mid"):
                new_test_creds["mid"] = request.POST.get("test_mid").strip()
            if request.POST.get("test_merchant_key"):
                new_test_creds["merchant_key"] = request.POST.get("test_merchant_key").strip()
            if request.POST.get("test_website"):
                new_test_creds["website"] = request.POST.get("test_website").strip()

            if request.POST.get("live_mid"):
                new_live_creds["mid"] = request.POST.get("live_mid").strip()
            if request.POST.get("live_merchant_key"):
                new_live_creds["merchant_key"] = request.POST.get("live_merchant_key").strip()
            if request.POST.get("live_website"):
                new_live_creds["website"] = request.POST.get("live_website").strip()

        elif provider == "payu":
            if request.POST.get("test_merchant_key"):
                new_test_creds["merchant_key"] = request.POST.get("test_merchant_key").strip()
            if request.POST.get("test_merchant_salt"):
                new_test_creds["merchant_salt"] = request.POST.get("test_merchant_salt").strip()

            if request.POST.get("live_merchant_key"):
                new_live_creds["merchant_key"] = request.POST.get("live_merchant_key").strip()
            if request.POST.get("live_merchant_salt"):
                new_live_creds["merchant_salt"] = request.POST.get("live_merchant_salt").strip()

        elif provider == "cashfree":
            if request.POST.get("test_app_id"):
                new_test_creds["app_id"] = request.POST.get("test_app_id").strip()
            if request.POST.get("test_secret_key"):
                new_test_creds["secret_key"] = request.POST.get("test_secret_key").strip()

            if request.POST.get("live_app_id"):
                new_live_creds["app_id"] = request.POST.get("live_app_id").strip()
            if request.POST.get("live_secret_key"):
                new_live_creds["secret_key"] = request.POST.get("live_secret_key").strip()

        # Encrypt and save TEST record
        test_key_val = new_test_creds.get("key_id") or new_test_creds.get("merchant_id") or new_test_creds.get("mid") or new_test_creds.get("merchant_key") or new_test_creds.get("app_id") or ""
        test_cfg.is_active = bool(test_key_val)
        test_cfg.is_live_selected = is_live_selected
        if new_test_creds:
            test_cfg.encrypted_credentials = encrypt_gateway_credentials(new_test_creds)
            test_cfg.key_display = mask_secret(test_key_val)
        test_cfg.save()

        # Encrypt and save LIVE record
        live_key_val = new_live_creds.get("key_id") or new_live_creds.get("merchant_id") or new_live_creds.get("mid") or new_live_creds.get("merchant_key") or new_live_creds.get("app_id") or ""
        live_cfg.is_active = bool(live_key_val)
        live_cfg.is_live_selected = is_live_selected
        if new_live_creds:
            live_cfg.encrypted_credentials = encrypt_gateway_credentials(new_live_creds)
            live_cfg.key_display = mask_secret(live_key_val)
        live_cfg.save()

        messages.success(request, f"Payment gateway configuration for {provider.title()} saved successfully.")
        next_url = reverse("company:payment_gateways")
        if company:
            next_url += f"?company_id={company.id}"
        return redirect(next_url)

    # Prepare masked views for form
    test_view = {
        "key_id": test_creds_raw.get("key_id", ""),
        "merchant_id": test_creds_raw.get("merchant_id", ""),
        "mid": test_creds_raw.get("mid", ""),
        "merchant_key": test_creds_raw.get("merchant_key", ""),
        "app_id": test_creds_raw.get("app_id", ""),
        "website": test_creds_raw.get("website", "WEBSTAGING"),
        "salt_index": test_creds_raw.get("salt_index", "1"),
        "has_secret": bool(test_creds_raw.get("key_secret") or test_creds_raw.get("salt_key") or test_creds_raw.get("secret_key")),
    }
    live_view = {
        "key_id": live_creds_raw.get("key_id", ""),
        "merchant_id": live_creds_raw.get("merchant_id", ""),
        "mid": live_creds_raw.get("mid", ""),
        "merchant_key": live_creds_raw.get("merchant_key", ""),
        "app_id": live_creds_raw.get("app_id", ""),
        "website": live_creds_raw.get("website", "DEFAULT"),
        "salt_index": live_creds_raw.get("salt_index", "1"),
        "has_secret": bool(live_creds_raw.get("key_secret") or live_creds_raw.get("salt_key") or live_creds_raw.get("secret_key")),
    }

    context = {
        "tenant": tenant,
        "company": company,
        "membership": membership,
        "provider": provider,
        "provider_name": provider.title(),
        "is_live_selected": bool(test_cfg.is_live_selected or live_cfg.is_live_selected),
        "test_creds": test_view,
        "live_creds": live_view,
        "signup_url": get_provider_signup_url(provider),
    }
    return render(request, "company/payment_gateways/configure.html", context)


@login_required
@require_POST
def payment_gateway_test_view(request: HttpRequest, provider: str) -> HttpResponse:
    """Test connection using official provider verification API."""
    target_comp = request.GET.get("company_id")
    tenant, company, _, _ = get_user_company_context(request.user, target_comp)
    if not tenant:
        messages.error(request, "Active tenant required.")
        return redirect("company:payment_gateways")

    from payments.models import TenantPaymentGatewayConfig
    from payments.services.gateway_manager import (
        get_active_gateway_config,
        test_gateway_connection,
    )

    config = get_active_gateway_config(tenant, preferred_provider=provider)
    if not config or not config.encrypted_credentials:
        messages.error(request, f"No active credentials configured for {provider.title()}.")
    else:
        success, message = test_gateway_connection(config)
        if success:
            messages.success(request, f"✓ {provider.title()} test passed: {message}")
        else:
            messages.error(request, f"✗ {provider.title()} test failed: {message}")

    next_url = reverse("company:payment_gateways")
    if company:
        next_url += f"?company_id={company.id}"
    return redirect(next_url)


@login_required
@require_POST
def payment_gateway_disconnect_view(request: HttpRequest, provider: str) -> HttpResponse:
    """Deactivate credentials for a provider without deleting transaction or webhook history."""
    target_comp = request.GET.get("company_id")
    tenant, company, _, _ = get_user_company_context(request.user, target_comp)
    if not tenant:
        messages.error(request, "Active tenant required.")
        return redirect("company:payment_gateways")

    from payments.models import TenantPaymentGatewayConfig
    TenantPaymentGatewayConfig.objects.filter(tenant=tenant, provider=provider).update(is_active=False)

    messages.info(request, f"Disconnected {provider.title()} payment gateway.")
    next_url = reverse("company:payment_gateways")
    if company:
        next_url += f"?company_id={company.id}"
    return redirect(next_url)


# ==============================================================================
# PAYMENT OPERATIONS CENTER & RECONCILIATION (PHASE 4)
# ==============================================================================
@login_required
def payment_operations_dashboard_view(request: HttpRequest) -> HttpResponse:
    """
    Global Payment Operations Center:
    Aggregates real transaction monitors, gateway health checks, reconciliation
    discrepancy detection, and webhook event audits.
    """
    target_comp = request.GET.get("company_id")
    tenant, company, membership, allowed_companies = get_user_company_context(request.user, target_comp)
    if not tenant:
        messages.error(request, "Active tenant required.")
        return redirect("company:overview")

    from payments.models import PaymentTransaction, TenantPaymentGatewayConfig, PaymentWebhookEventLog
    from django.db.models import Sum, Count

    # Query real tenant transaction metrics
    tenant_txns = PaymentTransaction.objects.filter(
        gateway_config__tenant=tenant
    ) | PaymentTransaction.objects.filter(
        user=request.user
    )

    total_count = tenant_txns.count()
    success_txns = tenant_txns.filter(status=PaymentTransaction.Status.SUCCESS)
    success_count = success_txns.count()
    success_amount = success_txns.aggregate(s=Sum("amount"))["s"] or Decimal("0.00")
    pending_count = tenant_txns.filter(status=PaymentTransaction.Status.PENDING).count()
    failed_count = tenant_txns.filter(status__in=[PaymentTransaction.Status.FAILED, PaymentTransaction.Status.CANCELLED]).count()

    metrics = {
        "total_count": total_count,
        "success_count": success_count,
        "success_amount": success_amount,
        "pending_count": pending_count,
        "failed_count": failed_count,
    }

    # Gateway volume distribution
    gateway_stats = tenant_txns.values("provider").annotate(
        count=Count("id"),
        total_amount=Sum("amount")
    ).order_by("-count")

    recent_transactions = tenant_txns.select_related("gateway_config").order_by("-id")[:20]

    # Inbound webhook audit logs
    webhook_events = PaymentWebhookEventLog.objects.filter(tenant=tenant).order_by("-created_at")[:20]

    context = {
        "tenant": tenant,
        "company": company,
        "membership": membership,
        "allowed_companies": allowed_companies,
        "metrics": metrics,
        "gateway_stats": gateway_stats,
        "recent_transactions": recent_transactions,
        "webhook_events": webhook_events,
    }
    return render(request, "company/payment_operations/dashboard.html", context)


@login_required
@require_POST
def payment_reconcile_txn_view(request: HttpRequest, transaction_id: int) -> HttpResponse:
    """Manually reconcile a pending transaction against provider API."""
    from payments.services.payment_orchestrator import UniversalPaymentOrchestrator
    try:
        res = UniversalPaymentOrchestrator.reconcile_transaction(transaction_id)
        if res.get("success"):
            messages.success(request, f"Transaction #{transaction_id} reconciled. Status: {res.get('status').upper()}.")
        else:
            messages.error(request, f"Reconciliation failed: {res.get('error')}")
    except Exception as exc:
        messages.error(request, f"Reconciliation error: {exc}")

    return redirect("company:payment_operations")


@login_required
@require_POST
def payment_refund_txn_view(request: HttpRequest, transaction_id: int) -> HttpResponse:
    """Execute refund via universal payment orchestrator."""
    reason = request.POST.get("reason", "").strip() or "Customer Requested Refund"
    from payments.services.payment_orchestrator import UniversalPaymentOrchestrator
    try:
        res = UniversalPaymentOrchestrator.execute_refund(
            transaction_id=transaction_id,
            reason=reason,
            user=request.user,
        )
        messages.success(request, f"✓ Refund of ₹{res.get('refunded_amount')} processed successfully for Transaction #{transaction_id}.")
    except Exception as exc:
        messages.error(request, f"Refund failed: {exc}")

    return redirect("company:payment_operations")





@login_required
def experience_mode_switch_view(request: HttpRequest) -> HttpResponse:
    from core_settings.experience_mode import set_user_experience_mode
    if request.method == "POST":
        mode = request.POST.get("experience_mode") or "BEGINNER"
        set_user_experience_mode(request, mode)
    next_url = request.POST.get("next") or request.META.get("HTTP_REFERER") or "/accounts/dashboard/"
    return redirect(next_url)
