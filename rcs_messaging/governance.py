"""Tenant-safe messaging content governance. No provider or dispatch calls."""
from __future__ import annotations

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.db.models import Max, Q
from django.utils import timezone

from core.services.business_context import authorize_user_permission
from .models import MessagingCampaignDraft, MessagingTemplateReview, MessagingTemplateVersion
from .services import ensure_tenant_access


def _can_review(actor, tenant):
    if actor.is_superuser or tenant.owner_id == actor.id:
        return True
    allowed, _ = authorize_user_permission(actor, "rcs_messaging.approve", resource=tenant)
    return bool(allowed and tenant.memberships.filter(user=actor, is_active=True).exists())


def _record(version, actor, action, comment=""):
    return MessagingTemplateReview.objects.create(version=version, actor=actor, action=action, comment=comment)


def _assert_asset_references_accessible(*, owner, references):
    """Validate known Studio/Video references without ever copying their files."""
    from content_studio.models import DesignTemplate, StudioMediaAsset
    from video_studio.models import VideoRenderJob

    for reference in references:
        try:
            system, kind, raw_id = str(reference).split(":", 2)
            object_id = int(raw_id)
        except (TypeError, ValueError):
            raise ValidationError("Invalid media reference.")
        if system == "content_studio" and kind == "template":
            permitted = DesignTemplate.objects.filter(pk=object_id).filter(Q(owner=owner) | Q(is_public=True)).exists()
        elif system == "content_studio" and kind == "media":
            permitted = StudioMediaAsset.objects.filter(pk=object_id, owner=owner).exists()
        elif system == "video_studio" and kind == "render":
            permitted = VideoRenderJob.objects.filter(pk=object_id, user=owner, status="completed").exclude(output_file="").exists()
        else:
            raise ValidationError("Unsupported media reference.")
        if not permitted:
            raise PermissionDenied("A referenced Studio asset is unavailable to this tenant.")


@transaction.atomic
def create_version(*, actor, tenant, source_system, source_reference, channel, content_snapshot, variable_schema=None, media_references=None, language="en", brand_reference="", change_summary=""):
    ensure_tenant_access(actor=actor, tenant=tenant)
    from core.services.business_context import resolve_business_owner
    _assert_asset_references_accessible(owner=resolve_business_owner(actor), references=media_references or [])
    current = MessagingTemplateVersion.objects.select_for_update().filter(tenant=tenant, source_system=source_system, source_reference=source_reference, channel=channel).aggregate(highest=Max("version_number"))["highest"] or 0
    version = MessagingTemplateVersion.objects.create(tenant=tenant, source_system=source_system, source_reference=source_reference, version_number=current + 1, channel=channel, language=language, content_snapshot=content_snapshot, variable_schema=variable_schema or [], media_references=media_references or [], brand_reference=brand_reference, change_summary=change_summary, created_by=actor)
    return version


@transaction.atomic
def submit_for_review(*, actor, version, comment=""):
    ensure_tenant_access(actor=actor, tenant=version.tenant)
    if version.created_by_id != actor.id and not _can_review(actor, version.tenant):
        raise PermissionDenied("Only the creator or an authorised reviewer can submit this version.")
    if version.status not in {MessagingTemplateVersion.Status.DRAFT, MessagingTemplateVersion.Status.CHANGES_REQUESTED}:
        raise ValidationError("Only a draft or changes-requested version can be submitted.")
    version.status = MessagingTemplateVersion.Status.SUBMITTED
    version.save(update_fields=["status", "updated_at"])
    _record(version, actor, MessagingTemplateReview.Action.SUBMITTED, comment)
    return version


@transaction.atomic
def review_version(*, actor, version, action, comment=""):
    ensure_tenant_access(actor=actor, tenant=version.tenant)
    if not _can_review(actor, version.tenant):
        raise PermissionDenied("Reviewer permission is required.")
    if version.created_by_id == actor.id:
        raise PermissionDenied("A creator cannot approve or reject their own version.")
    mapping = {
        MessagingTemplateReview.Action.UNDER_REVIEW: MessagingTemplateVersion.Status.UNDER_REVIEW,
        MessagingTemplateReview.Action.APPROVED: MessagingTemplateVersion.Status.APPROVED,
        MessagingTemplateReview.Action.CHANGES_REQUESTED: MessagingTemplateVersion.Status.CHANGES_REQUESTED,
        MessagingTemplateReview.Action.REJECTED: MessagingTemplateVersion.Status.REJECTED,
        MessagingTemplateReview.Action.ARCHIVED: MessagingTemplateVersion.Status.ARCHIVED,
    }
    if action not in mapping:
        raise ValidationError("Unsupported review action.")
    if version.status not in {MessagingTemplateVersion.Status.SUBMITTED, MessagingTemplateVersion.Status.UNDER_REVIEW, MessagingTemplateVersion.Status.APPROVED}:
        raise ValidationError("This version is not available for review.")
    if action in {MessagingTemplateReview.Action.REJECTED, MessagingTemplateReview.Action.CHANGES_REQUESTED} and not comment.strip():
        raise ValidationError("A review reason is required.")
    version.status = mapping[action]
    if action == MessagingTemplateReview.Action.APPROVED:
        version.approved_by = actor
        version.approved_at = timezone.now()
    version.save(update_fields=["status", "approved_by", "approved_at", "updated_at"])
    _record(version, actor, action, comment)
    return version


@transaction.atomic
def create_campaign_draft(*, actor, tenant, name, template_version, idempotency_key, intended_provider="", intended_sender="", schedule_config=None):
    ensure_tenant_access(actor=actor, tenant=tenant)
    if template_version.tenant_id != tenant.id or template_version.status != MessagingTemplateVersion.Status.APPROVED:
        raise ValidationError("Campaigns require an internally approved tenant template version.")
    draft, created = MessagingCampaignDraft.objects.get_or_create(tenant=tenant, idempotency_key=idempotency_key, defaults={"name": name, "channel": template_version.channel, "template_version": template_version, "content_snapshot": template_version.content_snapshot, "asset_references": template_version.media_references, "intended_provider": intended_provider, "intended_sender": intended_sender, "schedule_config": schedule_config or {}, "created_by": actor})
    if not created and (draft.template_version_id != template_version.id or draft.name != name):
        raise ValidationError("Campaign idempotency key is bound to a different draft.")
    return draft, created
