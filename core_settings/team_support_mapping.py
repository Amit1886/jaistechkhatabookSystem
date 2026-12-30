"""Audited, explicit Team & Support tenant mapping service."""
from django.core.exceptions import ValidationError
from django.db import transaction

from apps.platform.identity.models import Branch, Company, Tenant
from core_settings.models import CompanySettings, TeamSupportTenantMapping


@transaction.atomic
def approve_team_support_mapping(*, crm_company_id, tenant_id, platform_company_id, branch_id, actor, note=""):
    """Create the one-way mapping after a superadmin explicitly confirms it."""
    if not getattr(actor, "is_superuser", False):
        raise ValidationError("Only a superadmin can approve a Team & Support tenant mapping.")

    try:
        crm_company = CompanySettings.objects.select_for_update().get(pk=crm_company_id)
    except CompanySettings.DoesNotExist as exc:
        raise ValidationError({"crm_company": "Select an existing CRM company."}) from exc
    try:
        tenant = Tenant.objects.select_for_update().get(pk=tenant_id, status=Tenant.Status.ACTIVE)
    except Tenant.DoesNotExist as exc:
        raise ValidationError({"tenant": "Select an active Platform tenant."}) from exc
    try:
        platform_company = Company.objects.select_for_update().get(
            pk=platform_company_id,
            tenant=tenant,
            is_active=True,
        )
    except Company.DoesNotExist as exc:
        raise ValidationError({
            "platform_company": "Select an active Platform company that belongs to the selected tenant."
        }) from exc
    branch = None
    if branch_id:
        try:
            branch = Branch.objects.select_for_update().get(
                pk=branch_id,
                tenant=tenant,
                company=platform_company,
                is_active=True,
            )
        except Branch.DoesNotExist as exc:
            raise ValidationError({
                "branch": "Select an active branch that belongs to the selected Platform company and tenant."
            }) from exc

    existing = TeamSupportTenantMapping.objects.select_for_update().filter(crm_company=crm_company).first()
    if existing:
        if (
            existing.tenant_id == tenant.pk
            and existing.platform_company_id == platform_company.pk
            and existing.branch_id == (branch.pk if branch else None)
        ):
            return existing, False
        raise ValidationError("This CRM company is already mapped. Replace mappings through a separately audited change workflow.")

    if TeamSupportTenantMapping.objects.select_for_update().filter(platform_company=platform_company).exists():
        raise ValidationError("This Platform company is already mapped to a different CRM company.")

    mapping = TeamSupportTenantMapping(
        crm_company=crm_company,
        tenant=tenant,
        platform_company=platform_company,
        branch=branch,
        created_by=actor,
        approved_by=actor,
        note=(note or "").strip()[:500],
    )
    mapping.full_clean()
    mapping.save()
    return mapping, True
