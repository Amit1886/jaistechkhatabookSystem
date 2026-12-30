from __future__ import annotations

import json
import uuid

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import OperationalError
from django.db.models import Count
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST

from apps.platform.identity.models import Tenant
from core.services.business_context import resolve_business_owner
from .models import RCSAgent, RCSBrand, RCSConsent, RCSConversation, RCSMessage, RCSProviderAccount, RCSUsageRecord
from .services import create_outbound_draft, ensure_tenant_access, recipient_hash
from .content_library import convert_for_channel
from .governance import create_campaign_draft, review_version, submit_for_review
from .models import MessagingCampaignDraft, MessagingTemplateReview, MessagingTemplateVersion


def _tenant_for_request(request):
    owner = resolve_business_owner(request.user)
    return Tenant.objects.filter(owner=owner, status=Tenant.Status.ACTIVE).order_by("name").first()


def _migration_unavailable(exc):
    return "no such table" in str(exc).lower() or "no such column" in str(exc).lower()


@login_required
def hub(request):
    """Fail-closed Messaging Hub; no provider dispatch is available from this view."""
    try:
        tenant = _tenant_for_request(request)
        if not tenant:
            return render(request, "rcs_messaging/hub.html", {"tenant": None, "migration_ready": True, "setup_required": True})
        ensure_tenant_access(actor=request.user, tenant=tenant)
        brands = RCSBrand.objects.filter(tenant=tenant).select_related("provider_account").prefetch_related("agents")
        messages_qs = RCSMessage.objects.filter(conversation__tenant=tenant).select_related("conversation", "conversation__agent", "conversation__agent__brand").order_by("-created_at")[:25]
        message_statuses = {
            row["status"]: row["count"]
            for row in RCSMessage.objects.filter(conversation__tenant=tenant).values("status").annotate(count=Count("id"))
        }
        context = {
            "tenant": tenant,
            "migration_ready": True,
            "brands": brands,
            "agents": RCSAgent.objects.filter(brand__tenant=tenant).select_related("brand"),
            "messages_list": messages_qs,
            "providers": RCSProviderAccount.objects.filter(tenant=tenant),
            "consent_count": RCSConsent.objects.filter(tenant=tenant, opted_in=True, is_stopped=False).count(),
            "conversation_count": RCSConversation.objects.filter(tenant=tenant).count(),
            "usage_count": RCSUsageRecord.objects.filter(tenant=tenant).count(),
            "delivery_summary": {
                "pending": sum(message_statuses.get(status, 0) for status in (RCSMessage.Status.DRAFT, RCSMessage.Status.VALIDATED, RCSMessage.Status.QUEUED, RCSMessage.Status.PENDING)),
                "sent": message_statuses.get(RCSMessage.Status.SENT, 0),
                "delivered": message_statuses.get(RCSMessage.Status.DELIVERED, 0),
                "read": message_statuses.get(RCSMessage.Status.READ, 0),
                "failed": message_statuses.get(RCSMessage.Status.FAILED, 0),
            },
        }
        return render(request, "rcs_messaging/hub.html", context)
    except OperationalError as exc:
        if _migration_unavailable(exc):
            return render(request, "rcs_messaging/hub.html", {"migration_ready": False, "migration_error": "RCS foundation is installed in code but its additive migration is not yet applied to this database."})
        raise


@login_required
@require_POST
def create_brand_draft(request):
    try:
        tenant = _tenant_for_request(request)
        if not tenant:
            messages.error(request, "An active tenant is required before an RCS brand can be drafted.")
            return redirect("rcs_messaging:hub")
        ensure_tenant_access(actor=request.user, tenant=tenant)
        name = (request.POST.get("name") or "").strip()
        if not name:
            raise ValidationError("Brand name is required.")
        provider, _ = RCSProviderAccount.objects.get_or_create(tenant=tenant, provider_code="mock_sandbox", environment=RCSProviderAccount.Environment.SANDBOX, defaults={"created_by": request.user, "health_status": "unconfigured", "is_active": False})
        brand, created = RCSBrand.objects.get_or_create(tenant=tenant, name=name, defaults={"provider_account": provider, "created_by": request.user})
        messages.success(request, f"RCS brand draft {'created' if created else 'already exists'}: {brand.name}. It is not provider verified or launched.")
    except (PermissionDenied, ValidationError) as exc:
        messages.error(request, str(exc))
    return redirect("rcs_messaging:hub")


@login_required
@require_POST
def save_consent(request):
    try:
        tenant = _tenant_for_request(request)
        ensure_tenant_access(actor=request.user, tenant=tenant)
        recipient = (request.POST.get("recipient") or "").strip()
        channel = request.POST.get("channel")
        purpose = (request.POST.get("purpose") or "transactional").strip()
        if not recipient or channel not in {RCSConsent.Channel.RCS, RCSConsent.Channel.SMS}:
            raise ValidationError("Recipient and a valid channel are required.")
        consent, _ = RCSConsent.objects.update_or_create(tenant=tenant, recipient_hash=recipient_hash(recipient), channel=channel, purpose=purpose, defaults={"opted_in": request.POST.get("opted_in") == "on", "is_stopped": request.POST.get("opted_in") != "on", "evidence": {"source": "hub_manual", "reference": "manual-consent"}, "updated_by": request.user})
        messages.success(request, f"{consent.get_channel_display()} consent safely recorded.")
    except (PermissionDenied, ValidationError, AttributeError) as exc:
        messages.error(request, str(exc))
    return redirect("rcs_messaging:hub")


@login_required
@require_POST
def compose_draft(request):
    try:
        tenant = _tenant_for_request(request)
        ensure_tenant_access(actor=request.user, tenant=tenant)
        agent = RCSAgent.objects.select_related("brand").get(pk=request.POST.get("agent_id"), brand__tenant=tenant)
        payload = json.loads(request.POST.get("payload") or "{}")
        message, created = create_outbound_draft(actor=request.user, tenant=tenant, agent=agent, recipient=request.POST.get("recipient", ""), payload=payload, idempotency_key=request.POST.get("idempotency_key") or uuid.uuid4().hex)
        return JsonResponse({"ok": True, "created": created, "message_id": str(message.id), "status": message.status, "notice": "Validated draft only. No provider dispatch or billing was performed."})
    except (RCSAgent.DoesNotExist, PermissionDenied, ValidationError, json.JSONDecodeError) as exc:
        return JsonResponse({"ok": False, "error": str(exc)}, status=400)


@login_required
def message_detail(request, message_id):
    tenant = _tenant_for_request(request)
    try:
        ensure_tenant_access(actor=request.user, tenant=tenant)
        msg = RCSMessage.objects.select_related("conversation", "conversation__agent", "conversation__agent__brand").get(pk=message_id, conversation__tenant=tenant)
    except (RCSMessage.DoesNotExist, PermissionDenied):
        return JsonResponse({"ok": False, "error": "Message not found."}, status=404)
    return JsonResponse({"ok": True, "id": str(msg.id), "status": msg.status, "direction": msg.direction, "agent": msg.conversation.agent.name, "brand": msg.conversation.agent.brand.name, "created_at": msg.created_at.isoformat(), "payload": msg.payload})


@login_required
def studio_library(request):
    """Read-only, owner-scoped references to existing Studio/Video records."""
    from django.db.models import Q
    from content_studio.models import DesignTemplate, StudioMediaAsset
    from video_studio.models import VideoRenderJob

    tenant = _tenant_for_request(request)
    ensure_tenant_access(actor=request.user, tenant=tenant)
    owner = resolve_business_owner(request.user)
    query = (request.GET.get("q") or "").strip()
    kind = (request.GET.get("kind") or "all").strip()
    channel = (request.GET.get("channel") or "rcs").strip()
    items = []
    if kind in {"all", "templates"}:
        qs = DesignTemplate.objects.filter(is_active=True).filter(Q(is_public=True) | Q(owner=owner)).select_related("owner")
        if query:
            qs = qs.filter(Q(title__icontains=query) | Q(category__icontains=query) | Q(tags__icontains=query))
        for obj in qs[:30]:
            result = convert_for_channel(channel=channel, title=obj.title, config=obj.config, fallback_text=obj.description)
            items.append({"source": "content_studio_template", "reference": f"content_studio:template:{obj.pk}", "title": obj.title, "category": obj.category, "language": obj.language, "updated_at": obj.updated_at.isoformat(), "creator": obj.owner_id, "preview_url": obj.preview_image.url if obj.preview_image else obj.thumbnail.url, "compatibility": result.as_dict()})
    if kind in {"all", "media"}:
        qs = StudioMediaAsset.objects.filter(owner=owner)
        if query:
            qs = qs.filter(Q(name__icontains=query) | Q(category__icontains=query))
        for obj in qs[:30]:
            result = convert_for_channel(channel=channel, title=obj.name, media_url=obj.file.url)
            items.append({"source": "content_studio_media", "reference": f"content_studio:media:{obj.pk}", "title": obj.name, "category": obj.category, "media_type": obj.media_type, "updated_at": obj.updated_at.isoformat(), "preview_url": obj.thumbnail.url if obj.thumbnail else "", "compatibility": result.as_dict()})
    if kind in {"all", "video"}:
        for obj in VideoRenderJob.objects.filter(user=owner, status="completed").exclude(output_file="").select_related("project")[:30]:
            result = convert_for_channel(channel=channel, title=obj.project.title, media_url=obj.output_file.url)
            items.append({"source": "video_render", "reference": f"video_studio:render:{obj.pk}", "title": obj.project.title, "media_type": "video", "updated_at": obj.completed_at.isoformat() if obj.completed_at else obj.created_at.isoformat(), "preview_url": obj.thumbnail_file.url if obj.thumbnail_file else "", "compatibility": result.as_dict()})
    return JsonResponse({"ok": True, "channel": channel, "items": items, "local_only": True})


def _governance_ready():
    try:
        MessagingTemplateVersion.objects.exists()
        return True
    except OperationalError as exc:
        if _migration_unavailable(exc):
            return False
        raise


@login_required
def governance_dashboard(request):
    """Governance UI; safely read-only/unavailable until additive migration approval."""
    tenant = _tenant_for_request(request)
    if not tenant:
        return render(request, "rcs_messaging/governance.html", {"tenant": None, "migration_ready": _governance_ready()})
    ensure_tenant_access(actor=request.user, tenant=tenant)
    ready = _governance_ready()
    context = {"tenant": tenant, "migration_ready": ready, "versions": [], "campaigns": [], "review_queue": []}
    if ready:
        versions = MessagingTemplateVersion.objects.filter(tenant=tenant).select_related("created_by", "approved_by").prefetch_related("reviews")
        context.update({
            "versions": versions.order_by("-updated_at")[:100],
            "my_drafts": versions.filter(created_by=request.user, status__in=[MessagingTemplateVersion.Status.DRAFT, MessagingTemplateVersion.Status.CHANGES_REQUESTED]),
            "review_queue": versions.filter(status__in=[MessagingTemplateVersion.Status.SUBMITTED, MessagingTemplateVersion.Status.UNDER_REVIEW]).exclude(created_by=request.user),
            "campaigns": MessagingCampaignDraft.objects.filter(tenant=tenant).select_related("template_version").order_by("-updated_at")[:50],
        })
    return render(request, "rcs_messaging/governance.html", context)


@login_required
@require_POST
def governance_version_action(request, version_id, action):
    tenant = _tenant_for_request(request)
    if not _governance_ready():
        messages.error(request, "Messaging governance migration approval is required before this action.")
        return redirect("rcs_messaging:governance_dashboard")
    version = get_object_or_404(MessagingTemplateVersion, pk=version_id, tenant=tenant)
    try:
        if action == "submit":
            submit_for_review(actor=request.user, version=version, comment=request.POST.get("comment", ""))
        elif action in {"under_review", "approved", "changes_requested", "rejected", "archived"}:
            review_version(actor=request.user, version=version, action=action, comment=request.POST.get("comment", ""))
        else:
            raise ValidationError("Unknown governance action.")
        messages.success(request, "Governance action recorded.")
    except (PermissionDenied, ValidationError) as exc:
        messages.error(request, str(exc))
    return redirect("rcs_messaging:governance_dashboard")


@login_required
@require_POST
def governance_campaign_create(request):
    tenant = _tenant_for_request(request)
    if not _governance_ready():
        messages.error(request, "Messaging governance migration approval is required before campaign drafts can be created.")
        return redirect("rcs_messaging:governance_dashboard")
    try:
        version = get_object_or_404(MessagingTemplateVersion, pk=request.POST.get("template_version"), tenant=tenant)
        create_campaign_draft(actor=request.user, tenant=tenant, name=(request.POST.get("name") or "").strip(), template_version=version, idempotency_key=request.POST.get("idempotency_key") or uuid.uuid4().hex, intended_provider=(request.POST.get("intended_provider") or "").strip(), intended_sender=(request.POST.get("intended_sender") or "").strip())
        messages.success(request, "Campaign draft saved. It cannot send or queue messages.")
    except (PermissionDenied, ValidationError) as exc:
        messages.error(request, str(exc))
    return redirect("rcs_messaging:governance_dashboard")
