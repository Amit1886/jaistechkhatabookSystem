import logging
import os
from datetime import datetime
from django.apps import apps
from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import Q
from django.http import FileResponse, Http404, HttpRequest, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST
from apps.platform.workforce.models import (
    EmployeeProfile,
    TeamChannel,
    TeamChannelReadState,
    TeamMessage,
    TeamMessageAttachment,
    TeamMessageDelivery,
    TeamMessageReaction,
)

logger = logging.getLogger(__name__)
TenantMembership = apps.get_model("platform_identity", "TenantMembership")
MAX_CHAT_ATTACHMENT_BYTES = 10 * 1024 * 1024
SUPPORTED_REACTIONS = ("👍", "❤️", "😂", "😮", "😢", "🙏", "🎉", "🔥")


def get_user_company_context(user, target_comp=None):
    emp = EmployeeProfile.objects.filter(user=user, is_active=True).select_related("tenant", "company").first()
    if emp and emp.tenant:
        return emp.tenant, emp.company, None, []
    return None, None, None, []


def get_authorized_channels(tenant, company, user):
    qs = TeamChannel.objects.filter(tenant=tenant, is_active=True)
    user_id = user.id
    is_super = getattr(user, "is_superuser", False)
    authorized = []
    for ch in qs:
        cfg = ch.config or {}
        if is_super or ch.channel_type in ("PUBLIC", "COMPANY"):
            authorized.append(ch)
        elif ch.channel_type == "DIRECT":
            if user_id in cfg.get("members", []) or cfg.get("owner_id") == user_id:
                authorized.append(ch)
        elif ch.channel_type == "GROUP":
            if user_id in cfg.get("members", []) or cfg.get("created_by") == user_id:
                authorized.append(ch)
    return authorized


def _build_reactions_summary(msg):
    grouped = {}
    for r in TeamMessageReaction.objects.filter(message=msg).order_by("created_at"):
        grouped.setdefault(r.emoji, []).append(r.user_id)
    return [{"emoji": e, "count": len(uids), "user_ids": uids} for e, uids in grouped.items()]


def _validate_chat_attachment(uploaded_file):
    if not uploaded_file:
        return None, None
    if uploaded_file.size > MAX_CHAT_ATTACHMENT_BYTES:
        return None, "Attachment exceeds 10 MB limit."
    ext = os.path.splitext(uploaded_file.name or "")[1].lower()
    head = uploaded_file.read(16)
    uploaded_file.seek(0)
    if ext in (".jpg", ".jpeg") and head.startswith(b"\xff\xd8\xff"):
        return "image/jpeg", None
    if ext == ".png" and head.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png", None
    if ext == ".pdf" and head.startswith(b"%PDF"):
        return "application/pdf", None
    if ext == ".docx" and head.startswith(b"PK\x03\x04"):
        return "application/vnd.openxmlformats-officedocument.wordprocessingml.document", None
    if ext == ".xlsx" and head.startswith(b"PK\x03\x04"):
        return "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", None
    if ext == ".txt" and b"\x00" not in head:
        try:
            head.decode("utf-8")
            return "text/plain", None
        except UnicodeDecodeError:
            pass
    return None, "Unsupported or malformed attachment file."


@login_required
def communication_hub_view(request: HttpRequest) -> HttpResponse:
    from core_settings.models import SavedCompanyContact
    User = get_user_model()
    target_comp = request.GET.get("company_id")
    tenant, company, membership, allowed_companies = get_user_company_context(request.user, target_comp)
    if not tenant:
        messages.error(request, "No active organization found.")
        return redirect("company:overview")

    authorized_channels = get_authorized_channels(tenant, company, request.user)
    channel_id = request.GET.get("channel_id")
    active_channel = next((c for c in authorized_channels if str(c.id) == str(channel_id)), None) if channel_id else None
    if not active_channel and authorized_channels:
        active_channel = authorized_channels[0]

    if active_channel:
        latest_msg = TeamMessage.objects.filter(channel=active_channel, is_active=True).order_by("-created_at", "-id").first()
        latest_ts = latest_msg.created_at if latest_msg else timezone.now()
        rs, _ = TeamChannelReadState.objects.get_or_create(
            channel=active_channel, user=request.user,
            defaults={"last_read_message": latest_msg, "last_read_at": latest_ts},
        )
        if latest_ts > rs.last_read_at or (
            latest_ts == rs.last_read_at and latest_msg and (rs.last_read_message_id is None or str(latest_msg.id) > str(rs.last_read_message_id))
        ):
            rs.last_read_message = latest_msg
            rs.last_read_at = latest_ts
            rs.save(update_fields=["last_read_message", "last_read_at"])

    for ch in authorized_channels:
        last_msg = TeamMessage.objects.filter(channel=ch, is_active=True).order_by("-created_at", "-id").first()
        ch.last_message_preview = (last_msg.message[:40] + "...") if (last_msg and len(last_msg.message) > 40) else (last_msg.message if last_msg else "")
        ch.last_message_time = last_msg.created_at if last_msg else ch.updated_at
        rs, _ = TeamChannelReadState.objects.get_or_create(channel=ch, user=request.user, defaults={"last_read_at": timezone.now()})
        uq = Q(created_at__gt=rs.last_read_at)
        if rs.last_read_message_id:
            uq |= Q(created_at=rs.last_read_at, id__gt=rs.last_read_message_id)
        ch.unread_count = TeamMessage.objects.filter(uq, channel=ch, is_active=True).exclude(sender__user=request.user).count()
    authorized_channels.sort(key=lambda c: c.last_message_time, reverse=True)

    messages_list = []
    if active_channel:
        messages_list = list(TeamMessage.objects.filter(channel=active_channel, is_active=True).select_related("sender__user").prefetch_related("attachments").order_by("created_at", "id")[:100])
        other_rs = list(TeamChannelReadState.objects.filter(channel=active_channel).exclude(user=request.user))
        delivered_ids = set(TeamMessageDelivery.objects.filter(message__in=messages_list).values_list("message_id", flat=True))
        for m in messages_list:
            if m.sender and m.sender.user_id == request.user.id:
                is_read = any(r.last_read_at > m.created_at or (r.last_read_at == m.created_at and (r.last_read_message_id is None or str(r.last_read_message_id) >= str(m.id))) for r in other_rs)
                m.status_label = "Read" if is_read else ("Delivered" if m.id in delivered_ids else "Sent")
            else:
                m.status_label = ""
            m.reactions_summary = _build_reactions_summary(m)

    saved_map = dict(SavedCompanyContact.objects.filter(owner_user=request.user).values_list("target_user_id", "is_favorite"))
    seen_ids = {request.user.id}
    contact_directory = []
    for m in TenantMembership.objects.filter(tenant=tenant, company=company, is_active=True).select_related("user"):
        if m.user_id not in seen_ids and m.user.is_active:
            seen_ids.add(m.user_id)
            contact_directory.append({"id": m.user_id, "name": m.user.get_full_name() or m.user.username, "role": getattr(m.user, "role", "") or "employee", "is_saved": m.user_id in saved_map, "is_favorite": bool(saved_map.get(m.user_id, False))})

    owner_user = getattr(request.user, "parent", None) or request.user
    for lu in User.objects.filter(Q(parent=owner_user) | Q(id=owner_user.id), is_active=True):
        if lu.id not in seen_ids:
            seen_ids.add(lu.id)
            contact_directory.append({"id": lu.id, "name": lu.get_full_name() or lu.username, "role": getattr(lu, "role", "") or "employee", "is_saved": lu.id in saved_map, "is_favorite": bool(saved_map.get(lu.id, False))})

    company_members = list(
        TenantMembership.objects.filter(tenant=tenant, company=company, is_active=True)
        .exclude(user=request.user)
        .select_related("user")
    )

    return render(request, "company/communication_hub.html", {
        "tenant": tenant, "company": company, "membership": membership, "allowed_companies": allowed_companies,
        "channels": authorized_channels, "active_channel": active_channel, "chat_messages": messages_list,
        "company_members": company_members,
        "contact_directory": contact_directory, "unread_notifications_count": 0,
        "kpis": {"total_channels": len(authorized_channels), "unread_notifications": 0, "active_messages": len(messages_list), "company_contacts": len(contact_directory)},
    })


@login_required
@require_POST
def send_message_api(request: HttpRequest) -> HttpResponse:
    channel_id = request.POST.get("channel_id")
    msg_text = request.POST.get("message", "").strip()
    channel = get_object_or_404(TeamChannel, id=channel_id, is_active=True)
    tenant, company, _, _ = get_user_company_context(request.user)
    if not tenant or channel not in get_authorized_channels(tenant, company, request.user):
        return JsonResponse({"success": False, "error": "Forbidden."}, status=403)
    if not msg_text and "video_file" not in request.FILES and "attachment" not in request.FILES:
        return JsonResponse({"error": "Message content or attachment is required."}, status=400)

    reply_to_meta = None
    reply_to_id = (request.POST.get("reply_to_id") or "").strip()
    if reply_to_id:
        reply_msg = TeamMessage.objects.filter(id=reply_to_id, channel=channel, is_active=True).select_related("sender__user").first()
        if not reply_msg:
            return JsonResponse({"success": False, "error": "Invalid or cross-channel reply reference."}, status=400)
        r_meta = reply_msg.metadata or {}
        r_sender = (reply_msg.sender.user.get_full_name() or reply_msg.sender.user.username) if (reply_msg.sender and reply_msg.sender.user) else "Colleague"
        reply_to_meta = {"id": str(reply_msg.id), "sender": r_sender, "excerpt": "This message was deleted" if r_meta.get("deleted") else (reply_msg.message[:80] if reply_msg.message else "Attachment"), "is_deleted": bool(r_meta.get("deleted"))}

    attachment_file = request.FILES.get("attachment")
    att_mime = None
    if attachment_file:
        att_mime, att_err = _validate_chat_attachment(attachment_file)
        if att_err:
            return JsonResponse({"success": False, "error": att_err}, status=400)

    emp = EmployeeProfile.objects.filter(user=request.user, is_active=True).first()
    meta = {"reply_to": reply_to_meta} if reply_to_meta else {}
    team_msg = TeamMessage.objects.create(tenant=tenant, channel=channel, sender=emp, message=msg_text, message_type="TEXT", metadata=meta, is_active=True)

    attachments_payload = []
    if attachment_file:
        att_obj = TeamMessageAttachment.objects.create(message=team_msg, original_filename=(attachment_file.name or "attachment")[:255], file=attachment_file, content_type=att_mime or "application/octet-stream", file_size=attachment_file.size)
        attachments_payload.append({"id": att_obj.id, "filename": att_obj.original_filename, "content_type": att_obj.content_type, "file_size": att_obj.file_size, "url": reverse("company:download_attachment", args=[att_obj.id]), "is_image": att_obj.content_type.startswith("image/")})

    def _broadcast():
        try:
            member_ids = [uid for uid in ((channel.config or {}).get("members") or []) if uid != request.user.id]
            cat = "direct_message" if channel.channel_type == "DIRECT" else "group_message"
            sender_disp = request.user.get_full_name() or request.user.username
            for uid in member_ids:
                _emit_notification(
                    uid,
                    tenant.id,
                    emp.company_id,
                    cat,
                    f"New message from {sender_disp}",
                    team_msg.message or "Sent an attachment",
                    action_url=f"/company/communication/?channel_id={channel.id}",
                    event_key=f"msg:{team_msg.id}:{uid}",
                    event_type=cat,
                    related_object_type="TeamMessage",
                    related_object_id=str(team_msg.id),
                )
        except Exception as exc:
            logger.warning("Message notification emit failed: %s", exc)
        try:
            from asgiref.sync import async_to_sync
            from channels.layers import get_channel_layer
            layer = get_channel_layer()
            if layer:
                async_to_sync(layer.group_send)(f"company_chat_{channel.id}", {"type": "chat_message", "message_id": str(team_msg.id), "sender_id": request.user.id, "sender": request.user.get_full_name() or request.user.username, "text": team_msg.message, "message_type": team_msg.message_type, "metadata": team_msg.metadata, "attachments": attachments_payload, "created_at": team_msg.created_at.strftime("%I:%M %p")})
        except Exception as exc:
            logger.warning("Communication WebSocket broadcast failed: %s", exc)

    transaction.on_commit(_broadcast)
    if request.headers.get("x-requested-with") == "XMLHttpRequest":
        return JsonResponse({"success": True, "message_id": str(team_msg.id), "sender": request.user.get_full_name() or request.user.username, "text": team_msg.message, "message_type": team_msg.message_type, "metadata": team_msg.metadata, "attachments": attachments_payload, "created_at": team_msg.created_at.strftime("%I:%M %p")})
    return redirect(f"{reverse('company:communication')}?channel_id={channel.id}")


@login_required
@require_POST
def start_direct_chat_api(request: HttpRequest) -> HttpResponse:
    User = get_user_model()
    target_user_id = request.POST.get("target_user_id")
    target_user = get_object_or_404(User, id=target_user_id, is_active=True)
    tenant, company, _, _ = get_user_company_context(request.user)
    if not tenant:
        raise PermissionDenied("Active tenant required.")
    if not TenantMembership.objects.filter(tenant=tenant, company=company, user=target_user, is_active=True).exists():
        raise PermissionDenied("Cross-company direct chat forbidden.")
    for ch in TeamChannel.objects.filter(tenant=tenant, channel_type="DIRECT", is_active=True):
        members = (ch.config or {}).get("members", [])
        if set(members) == {request.user.id, target_user.id}:
            return redirect(f"{reverse('company:communication')}?channel_id={ch.id}")
    ch = TeamChannel.objects.create(tenant=tenant, name=f"{request.user.username} & {target_user.username}", channel_type="DIRECT", config={"members": [request.user.id, target_user.id], "company_id": str(company.id) if company else None}, is_active=True)
    return redirect(f"{reverse('company:communication')}?channel_id={ch.id}")


@login_required
@require_POST
def create_group_channel_api(request: HttpRequest) -> HttpResponse:
    group_name = (request.POST.get("name") or "Team Group").strip()[:120]
    raw_members = request.POST.getlist("members") or request.POST.getlist("member_ids")
    tenant, company, _, _ = get_user_company_context(request.user)
    if not tenant:
        raise PermissionDenied("Active tenant required.")
    valid_members = list(TenantMembership.objects.filter(tenant=tenant, company=company, user_id__in=raw_members, is_active=True).values_list("user_id", flat=True))
    if request.user.id not in valid_members:
        valid_members.append(request.user.id)
    ch = TeamChannel.objects.create(tenant=tenant, name=group_name, channel_type="GROUP", config={"created_by": request.user.id, "members": valid_members, "company_id": str(company.id) if company else None}, is_active=True)
    return redirect(f"{reverse('company:communication')}?channel_id={ch.id}")


@login_required
@require_POST
def toggle_saved_contact_api(request: HttpRequest) -> HttpResponse:
    from core_settings.models import SavedCompanyContact
    tenant, company, _, _ = get_user_company_context(request.user)
    if not tenant or not company:
        return JsonResponse({"success": False, "error": "No active company context."}, status=403)
    target_id = (request.POST.get("target_user_id") or "").strip()
    op = (request.POST.get("op") or "save").strip().lower()
    if not target_id.isdigit() or int(target_id) == request.user.id:
        return JsonResponse({"success": False, "error": "Invalid target user."}, status=400)
    if not TenantMembership.objects.filter(tenant=tenant, company=company, user_id=int(target_id), is_active=True).exists():
        return JsonResponse({"success": False, "error": "Forbidden."}, status=403)
    if op == "remove":
        SavedCompanyContact.objects.filter(owner_user=request.user, target_user_id=int(target_id)).delete()
        return JsonResponse({"success": True, "is_saved": False, "is_favorite": False})
    obj, _ = SavedCompanyContact.objects.get_or_create(owner_user=request.user, target_user_id=int(target_id), defaults={"company": company})
    if op == "favorite":
        obj.is_favorite = not obj.is_favorite
        obj.save(update_fields=["is_favorite"])
    return JsonResponse({"success": True, "is_saved": True, "is_favorite": obj.is_favorite})


@login_required
@require_POST
def edit_message_api(request: HttpRequest, message_id) -> HttpResponse:
    msg = get_object_or_404(TeamMessage.objects.select_related("channel", "sender__user"), id=message_id, is_active=True)
    if not msg.sender or msg.sender.user_id != request.user.id:
        return JsonResponse({"success": False, "error": "Only the sender can edit this message."}, status=403)
    meta = dict(msg.metadata or {})
    if meta.get("deleted"):
        return JsonResponse({"success": False, "error": "Cannot edit a deleted message."}, status=400)
    new_text = (request.POST.get("message") or "").strip()
    if not new_text:
        return JsonResponse({"success": False, "error": "Message text cannot be empty."}, status=400)
    msg.message = new_text
    meta["edited"] = True
    meta["edited_at"] = timezone.now().isoformat()
    msg.metadata = meta
    msg.save(update_fields=["message", "metadata"])
    def _b():
        try:
            from asgiref.sync import async_to_sync
            from channels.layers import get_channel_layer
            layer = get_channel_layer()
            if layer:
                async_to_sync(layer.group_send)(f"company_chat_{msg.channel_id}", {"type": "chat_message_edited", "message_id": str(msg.id), "text": msg.message, "edited": True})
        except Exception:
            pass
    transaction.on_commit(_b)
    return JsonResponse({"success": True, "message_id": str(msg.id), "text": msg.message, "edited": True})


@login_required
@require_POST
def delete_message_api(request: HttpRequest, message_id) -> HttpResponse:
    msg = get_object_or_404(TeamMessage.objects.select_related("channel", "sender__user"), id=message_id, is_active=True)
    if not msg.sender or msg.sender.user_id != request.user.id:
        return JsonResponse({"success": False, "error": "Only the sender can delete this message."}, status=403)
    meta = dict(msg.metadata or {})
    if meta.get("deleted"):
        return JsonResponse({"success": False, "error": "Message already deleted."}, status=400)
    meta["deleted"] = True
    msg.metadata = meta
    msg.message = ""
    msg.save(update_fields=["message", "metadata"])
    def _b():
        try:
            from asgiref.sync import async_to_sync
            from channels.layers import get_channel_layer
            layer = get_channel_layer()
            if layer:
                async_to_sync(layer.group_send)(f"company_chat_{msg.channel_id}", {"type": "chat_message_deleted", "message_id": str(msg.id)})
        except Exception:
            pass
    transaction.on_commit(_b)
    return JsonResponse({"success": True, "message_id": str(msg.id), "deleted": True})


@login_required
@require_POST
def pin_message_api(request: HttpRequest, message_id) -> HttpResponse:
    tenant, comp, _, _ = get_user_company_context(request.user)
    if not tenant or not comp:
        return JsonResponse({"error": "No company context"}, status=403)
    msg = get_object_or_404(TeamMessage.objects.select_related("channel"), id=message_id, channel__tenant=tenant, is_active=True)
    if msg.channel_id not in [c.id for c in get_authorized_channels(tenant, comp, request.user)]:
        return JsonResponse({"error": "Unauthorized"}, status=403)
    meta = dict(msg.metadata or {})
    is_pinned = not bool(meta.get("is_pinned", False))
    meta["is_pinned"] = is_pinned
    meta["pinned_by"] = (request.user.get_full_name() or request.user.username) if is_pinned else None
    msg.metadata = meta
    msg.save(update_fields=["metadata"])
    layer = get_channel_layer()
    if layer:
        try:
            async_to_sync(layer.group_send)(
                f"chat_{msg.channel_id}",
                {"type": "chat_message_pinned", "message_id": str(msg.id), "is_pinned": is_pinned},
            )
        except Exception:
            pass
    return JsonResponse({"success": True, "message_id": str(msg.id), "is_pinned": is_pinned})


def _notif_cache_key(user_id, tenant_id):
    return f"billentra_notifs:{tenant_id}:{user_id}"


def _notif_pref_key(user_id, tenant_id):
    return f"billentra_notif_prefs:{tenant_id}:{user_id}"


def _emit_notification(recipient_user_id, tenant_id, company_id, category, title, message, action_url="", event_key=None, event_type="", related_object_type="", related_object_id=""):
    from core_settings.models import CompanyNotification
    if event_key:
        obj, created = CompanyNotification.objects.get_or_create(
            tenant_id=tenant_id,
            recipient_id=recipient_user_id,
            event_key=event_key,
            defaults={
                "company_id": company_id,
                "category": category,
                "event_type": event_type,
                "title": title[:120],
                "message": message[:255],
                "related_object_type": related_object_type,
                "related_object_id": str(related_object_id) if related_object_id else "",
                "action_url": action_url[:255],
            },
        )
        return obj if created else None
    return CompanyNotification.objects.create(
        tenant_id=tenant_id,
        company_id=company_id,
        recipient_id=recipient_user_id,
        category=category,
        event_type=event_type,
        title=title[:120],
        message=message[:255],
        related_object_type=related_object_type,
        related_object_id=str(related_object_id) if related_object_id else "",
        action_url=action_url[:255],
    )


@login_required
def notifications_list_api(request: HttpRequest) -> HttpResponse:
    from core_settings.models import CompanyNotification
    tenant, comp, _, _ = get_user_company_context(request.user)
    if not tenant or not comp:
        return JsonResponse({"error": "No company context"}, status=403)
    qs = CompanyNotification.objects.filter(tenant_id=tenant.id, company_id=comp.id, recipient=request.user)
    unread_count = qs.filter(is_read=False).count()
    if request.GET.get("filter", "all") == "unread":
        qs = qs.filter(is_read=False)
    page = max(1, int(request.GET.get("page", 1) or 1))
    per_page = 20
    start = (page - 1) * per_page
    total = qs.count()
    items = [
        {
            "id": str(n.id),
            "category": n.category,
            "title": n.title,
            "message": n.message,
            "action_url": n.action_url,
            "is_read": n.is_read,
            "read_at": n.read_at.isoformat() if n.read_at else None,
            "created_at": n.created_at.isoformat(),
        }
        for n in qs[start:start + per_page]
    ]
    return JsonResponse({"success": True, "unread_count": unread_count, "total": total, "page": page, "notifications": items})


@login_required
@require_POST
def notifications_mark_read_api(request: HttpRequest) -> HttpResponse:
    from core_settings.models import CompanyNotification
    tenant, comp, _, _ = get_user_company_context(request.user)
    if not tenant or not comp:
        return JsonResponse({"error": "No company context"}, status=403)
    qs = CompanyNotification.objects.filter(tenant_id=tenant.id, company_id=comp.id, recipient=request.user, is_read=False)
    notif_id = request.POST.get("notification_id")
    mark_all = request.POST.get("all") == "1"
    if not mark_all and notif_id:
        qs = qs.filter(id=notif_id)
    elif not mark_all:
        qs = qs.none()
    changed = qs.update(is_read=True, read_at=timezone.now())
    unread_count = CompanyNotification.objects.filter(tenant_id=tenant.id, company_id=comp.id, recipient=request.user, is_read=False).count()
    return JsonResponse({"success": True, "marked": changed, "unread_count": unread_count})


@login_required
def notifications_preferences_api(request: HttpRequest) -> HttpResponse:
    from django.core.cache import cache
    tenant, comp, _, _ = get_user_company_context(request.user)
    if not tenant or not comp:
        return JsonResponse({"error": "No company context"}, status=403)
    key = _notif_pref_key(request.user.id, tenant.id)
    prefs = dict(cache.get(key) or {"direct_message": True, "group_message": True, "mention": True, "incoming_call": True, "sound": True})
    if request.method == "POST":
        for k in ("direct_message", "group_message", "mention", "incoming_call", "sound"):
            if k in request.POST:
                prefs[k] = request.POST.get(k) in ("1", "true", "True", "on")
        cache.set(key, prefs, timeout=86400)
    return JsonResponse({"success": True, "preferences": prefs})


def _build_ice_servers():
    import os
    stun_raw = (os.environ.get("STUN_URL") or "stun:stun.l.google.com:19302").strip()
    servers = [{"urls": u.strip()} for u in stun_raw.split(",") if u.strip()]
    turn_raw = (os.environ.get("TURN_URL") or "").strip()
    turn_user = (os.environ.get("TURN_USERNAME") or "").strip()
    turn_cred = (os.environ.get("TURN_CREDENTIAL") or "").strip()
    turn_configured = False
    if turn_raw and turn_user and turn_cred:
        for u in turn_raw.split(","):
            u = u.strip()
            if u.startswith(("turn:", "turns:")):
                servers.append({"urls": u, "username": turn_user, "credential": turn_cred})
                turn_configured = True
    return servers, turn_configured


@login_required
def call_ice_config_api(request: HttpRequest) -> HttpResponse:
    tenant, comp, _, _ = get_user_company_context(request.user)
    if not tenant or not comp:
        return JsonResponse({"error": "No company context"}, status=403)
    servers, turn_configured = _build_ice_servers()
    return JsonResponse({"success": True, "iceServers": servers, "turn_configured": turn_configured})


@login_required
@require_POST
def toggle_reaction_api(request: HttpRequest, message_id) -> HttpResponse:
    msg = get_object_or_404(TeamMessage.objects.select_related("channel"), id=message_id, is_active=True)
    if (msg.metadata or {}).get("deleted"):
        return JsonResponse({"success": False, "error": "Cannot react to a deleted message."}, status=400)
    tenant, company, _, _ = get_user_company_context(request.user)
    if not tenant or msg.channel not in get_authorized_channels(tenant, company, request.user):
        return JsonResponse({"success": False, "error": "Forbidden."}, status=403)
    emoji = (request.POST.get("emoji") or "").strip()
    if emoji not in SUPPORTED_REACTIONS:
        return JsonResponse({"success": False, "error": "Unsupported emoji."}, status=400)
    op = (request.POST.get("op") or "toggle").strip().lower()
    if op == "add":
        TeamMessageReaction.objects.get_or_create(message=msg, user=request.user, emoji=emoji)
    elif op == "remove":
        TeamMessageReaction.objects.filter(message=msg, user=request.user, emoji=emoji).delete()
    else:
        existing = TeamMessageReaction.objects.filter(message=msg, user=request.user, emoji=emoji)
        if existing.exists():
            existing.delete()
        else:
            TeamMessageReaction.objects.create(message=msg, user=request.user, emoji=emoji)
    summary = _build_reactions_summary(msg)
    def _b():
        try:
            from asgiref.sync import async_to_sync
            from channels.layers import get_channel_layer
            layer = get_channel_layer()
            if layer:
                async_to_sync(layer.group_send)(f"company_chat_{msg.channel_id}", {"type": "chat_reaction_updated", "message_id": str(msg.id), "reactions": summary})
        except Exception:
            pass
    transaction.on_commit(_b)
    return JsonResponse({"success": True, "message_id": str(msg.id), "emoji": emoji, "reactions": summary})


@login_required
def download_attachment_api(request: HttpRequest, attachment_id: int) -> HttpResponse:
    att = get_object_or_404(TeamMessageAttachment.objects.select_related("message__channel"), id=attachment_id)
    if not att.message.is_active:
        raise Http404("Attachment unavailable.")
    tenant, company, _, _ = get_user_company_context(request.user)
    if not tenant or att.message.channel not in get_authorized_channels(tenant, company, request.user):
        raise PermissionDenied("You do not have access to this attachment.")
    if not att.file:
        raise Http404("File missing from storage.")
    try:
        fh = att.file.open("rb")
    except (FileNotFoundError, OSError):
        raise Http404("File missing from storage.")
    return FileResponse(fh, as_attachment=True, filename=att.original_filename, content_type=att.content_type)


@login_required
def search_messages_api(request: HttpRequest) -> HttpResponse:
    q = (request.GET.get("q") or "").strip()
    if len(q) < 2:
        return JsonResponse({"success": False, "error": "Search query must be at least 2 characters."}, status=400)
    tenant, company, _, _ = get_user_company_context(request.user)
    if not tenant:
        return JsonResponse({"success": False, "error": "Active tenant required."}, status=403)
    channel_ids = [ch.id for ch in get_authorized_channels(tenant, company, request.user)]
    if not channel_ids:
        return JsonResponse({"success": True, "results": [], "page": 1, "has_next": False, "total": 0})
    qs = TeamMessage.objects.filter(channel_id__in=channel_ids, is_active=True).exclude(metadata__deleted=True).filter(
        Q(message__icontains=q) | Q(sender__user__username__icontains=q) | Q(sender__user__first_name__icontains=q)
        | Q(sender__user__last_name__icontains=q) | Q(channel__name__icontains=q) | Q(attachments__original_filename__icontains=q)
    ).select_related("channel", "sender__user").prefetch_related("attachments").distinct().order_by("-created_at", "-id")
    date_from = (request.GET.get("date_from") or "").strip()
    date_to = (request.GET.get("date_to") or "").strip()
    try:
        if date_from:
            qs = qs.filter(created_at__date__gte=datetime.strptime(date_from, "%Y-%m-%d").date())
        if date_to:
            qs = qs.filter(created_at__date__lte=datetime.strptime(date_to, "%Y-%m-%d").date())
    except ValueError:
        return JsonResponse({"success": False, "error": "Invalid date format. Use YYYY-MM-DD."}, status=400)
    try:
        page = max(1, int(request.GET.get("page", 1)))
        page_size = min(50, max(1, int(request.GET.get("page_size", 20))))
    except ValueError:
        return JsonResponse({"success": False, "error": "Invalid pagination parameters."}, status=400)
    total = qs.count()
    offset = (page - 1) * page_size
    results = []
    for m in qs[offset:offset + page_size]:
        sender_name = (m.sender.user.get_full_name() or m.sender.user.username) if (m.sender and m.sender.user) else "Colleague"
        atts = list(m.attachments.all())
        att_name = atts[0].original_filename if atts else ""
        excerpt = (m.message[:100] + "...") if len(m.message) > 100 else (m.message or att_name or "Attachment")
        results.append({"message_id": str(m.id), "channel_id": str(m.channel_id), "channel_name": m.channel.name, "channel_type": m.channel.channel_type, "sender": sender_name, "excerpt": excerpt, "attachment_filename": att_name, "created_at": m.created_at.strftime("%b %d, %I:%M %p"), "url": f"{reverse('company:communication')}?channel_id={m.channel_id}&highlight={m.id}"})
    return JsonResponse({"success": True, "results": results, "page": page, "has_next": (offset + page_size) < total, "total": total})


@login_required
@require_POST
def call_start_api(request: HttpRequest) -> HttpResponse:
    from apps.platform.workforce.models import TeamCallSession, TeamCallParticipant
    channel_id = request.POST.get("channel_id")
    call_type = (request.POST.get("call_type") or "audio").lower()
    if call_type not in ("audio", "video"):
        return JsonResponse({"success": False, "error": "Invalid call_type."}, status=400)
    channel = get_object_or_404(TeamChannel, id=channel_id, is_active=True)
    tenant, company, _, _ = get_user_company_context(request.user)
    if not tenant or channel not in get_authorized_channels(tenant, company, request.user):
        return JsonResponse({"success": False, "error": "Forbidden."}, status=403)
    if TeamCallSession.objects.filter(channel=channel, status__in=("ringing", "active")).exists():
        return JsonResponse({"success": False, "error": "A call is already active in this channel."}, status=409)
    scope = "group" if channel.channel_type == "GROUP" else "direct"
    session = TeamCallSession.objects.create(tenant=tenant, channel=channel, initiator=request.user, call_type=call_type, scope=scope, status="ringing")
    TeamCallParticipant.objects.get_or_create(session=session, user=request.user)
    return JsonResponse({"success": True, "session_id": str(session.id), "call_type": call_type, "scope": scope, "status": session.status})


@login_required
@require_POST
def call_end_api(request: HttpRequest, session_id) -> HttpResponse:
    from apps.platform.workforce.models import TeamCallSession, TeamCallParticipant
    session = get_object_or_404(TeamCallSession.objects.select_related("channel"), id=session_id)
    tenant, company, _, _ = get_user_company_context(request.user)
    if not tenant or session.channel not in get_authorized_channels(tenant, company, request.user):
        return JsonResponse({"success": False, "error": "Forbidden."}, status=403)
    outcome = (request.POST.get("outcome") or "completed").lower()
    if outcome not in ("completed", "missed", "declined", "cancelled", "failed"):
        outcome = "completed"
    session.status = outcome
    session.ended_at = timezone.now()
    session.save(update_fields=["status", "ended_at"])
    TeamCallParticipant.objects.filter(session=session, left_at__isnull=True).update(left_at=timezone.now())
    return JsonResponse({"success": True, "session_id": str(session.id), "status": session.status})


@login_required
def call_history_api(request: HttpRequest) -> HttpResponse:
    from datetime import timedelta
    from apps.platform.workforce.models import TeamCallSession
    tenant, company, _, _ = get_user_company_context(request.user)
    if not tenant:
        return JsonResponse({"success": False, "error": "Active tenant required."}, status=403)

    authorized_channels = get_authorized_channels(tenant, company, request.user)
    channel_ids = [ch.id for ch in authorized_channels]
    qs = TeamCallSession.objects.filter(
        tenant=tenant,
        channel_id__in=channel_ids,
    ).select_related("channel", "initiator").order_by("-started_at", "-id")

    f_dir = (request.GET.get("filter") or "all").lower()
    if f_dir == "missed":
        qs = qs.filter(status="missed").exclude(initiator=request.user)
    elif f_dir == "incoming":
        qs = qs.exclude(initiator=request.user)
    elif f_dir == "outgoing":
        qs = qs.filter(initiator=request.user)

    c_type = (request.GET.get("call_type") or "").lower()
    if c_type in ("audio", "video"):
        qs = qs.filter(call_type=c_type)

    q = (request.GET.get("q") or "").strip().lower()
    today = timezone.localdate()
    yesterday = today - timedelta(days=1)
    week_ago = today - timedelta(days=7)

    results = []
    for s in qs[:50]:
        direction = "outgoing" if s.initiator_id == request.user.id else "incoming"
        initiator_name = s.initiator.get_full_name() or s.initiator.username
        display_name = s.channel.name if s.scope == "group" else (s.channel.name if direction == "outgoing" else initiator_name)
        if q and q not in display_name.lower() and q not in initiator_name.lower():
            continue
        dur = 0
        if s.status == "completed" and s.ended_at and s.started_at:
            dur = max(0, int((s.ended_at - s.started_at).total_seconds()))
        s_date = timezone.localtime(s.started_at).date()
        if s_date == today:
            d_group = "Today"
        elif s_date == yesterday:
            d_group = "Yesterday"
        elif s_date >= week_ago:
            d_group = "Previous 7 Days"
        else:
            d_group = "Older"
        results.append({
            "session_id": str(s.id),
            "channel_id": str(s.channel_id),
            "display_name": display_name,
            "call_type": s.call_type,
            "scope": s.scope,
            "direction": direction,
            "status": s.status,
            "duration_seconds": dur,
            "date_group": d_group,
            "started_at": timezone.localtime(s.started_at).strftime("%b %d, %I:%M %p"),
        })

    return JsonResponse({"success": True, "results": results, "total": len(results)})


@login_required
@require_POST
def call_token_api(request: HttpRequest) -> HttpResponse:
    import os
    from django.conf import settings
    from apps.platform.workforce.services.calling.livekit_service import (
        generate_livekit_token,
        get_calling_provider,
        get_room_name,
    )
    channel_id = request.POST.get("channel_id")
    channel = get_object_or_404(TeamChannel, id=channel_id, is_active=True)
    tenant, company, _, _ = get_user_company_context(request.user)
    if not tenant or channel not in get_authorized_channels(tenant, company, request.user):
        return JsonResponse({"success": False, "error": "Forbidden."}, status=403)

    provider = get_calling_provider()
    if provider != "livekit":
        return JsonResponse({"success": True, "provider": "mesh", "sfu_available": False})

    room = get_room_name(tenant, channel)
    token = generate_livekit_token(request.user, room)
    lk_url = getattr(settings, "LIVEKIT_URL", None) or os.environ.get("LIVEKIT_URL", "")
    return JsonResponse({"success": True, "provider": "livekit", "sfu_available": True, "url": lk_url, "room": room, "token": token})
