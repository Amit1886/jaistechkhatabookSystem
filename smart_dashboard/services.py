from __future__ import annotations

from django.apps import apps
from django.conf import settings
from django.db import models
from django.utils import timezone


def _get_user_company(user):
    try:
        profile = getattr(user, "khata_profile", None) or getattr(user, "userprofile", None)
        if profile:
            return getattr(profile, "company", None)
    except Exception:
        pass
    return None


def _has_permission(user, permission_codename: str) -> bool:
    try:
        return user.has_perm(permission_codename) or user.groups.filter(
            permissions__codename=permission_codename
        ).exists()
    except Exception:
        return False


def get_enabled_notification_channels(user):
    from smart_dashboard.models import UserNotificationPreference

    try:
        pref = user.notification_preference
    except UserNotificationPreference.DoesNotExist:
        return ["in_app", "browser"]

    channels = []
    if pref.in_app_notifications:
        channels.append("in_app")
    if pref.browser_notifications:
        channels.append("browser")
    if pref.email_notifications:
        channels.append("email")
    if pref.sms_notifications:
        channels.append("sms")
    if pref.whatsapp_notifications:
        channels.append("whatsapp")
    if pref.rcs_notifications:
        channels.append("rcs")
    return channels


def render_template(template_body: str, context: dict) -> str:
    from django.template import Context, Template

    try:
        return Template(template_body).render(Context(context))
    except Exception:
        return template_body


def get_applicable_templates(template_type: str, channel: str):
    from smart_dashboard.models import NotificationTemplate

    q = NotificationTemplate.objects.filter(
        template_type=template_type,
        channel=channel,
        is_active=True,
    )
    return list(q.order_by("-created_at")[:1])


def send_notification(
    *,
    user,
    template_type: str,
    context: dict | None = None,
    data: dict | None = None,
    level: str = "info",
    title: str = "",
    body: str = "",
) -> models.Model | None:
    from notifications.models import Notification
    from notifications.services import notify_user

    context = context or {}
    company = _get_user_company(user)

    notification = notify_user(
        user=user,
        title=title or "",
        body=body or "",
        level=level,
        data=data or {},
    )

    enabled_channels = get_enabled_notification_channels(user)
    pref = getattr(user, "notification_preference", None)
    in_quiet_hours = pref.is_in_quiet_hours() if pref else False

    for channel in enabled_channels:
        if in_quiet_hours and channel in ("sms", "whatsapp", "email", "rcs", "browser"):
            from smart_dashboard.models import DeliveryLog
            from notifications.models import Notification as NotifModel

            DeliveryLog.objects.create(
                notification=notification,
                channel=channel,
                status="skipped",
                failure_reason="Skipped due to quiet hours",
            )
            continue

        templates = get_applicable_templates(template_type, channel)
        if not templates:
            if channel == "in_app":
                from smart_dashboard.models import DeliveryLog

                DeliveryLog.objects.create(
                    notification=notification,
                    channel=channel,
                    status="sent",
                )
            continue

        tmpl = templates[0]
        rendered_subject = render_template(tmpl.subject, context) if tmpl.subject else ""
        rendered_body = render_template(tmpl.body_template, context)

        result = _dispatch_channel(
            channel=channel,
            user=user,
            notification=notification,
            subject=rendered_subject,
            body=rendered_body,
            context=context,
        )

    return notification


def _dispatch_channel(*, channel: str, user, notification, subject: str, body: str, context: dict):
    from smart_dashboard.models import DeliveryLog
    from smart_dashboard.models import NotificationAudit

    provider_name = ""

    if channel == "in_app":
        status = "sent"
    elif channel == "browser":
        status = "sent"
    elif channel == "email":
        status = _send_email(user=user, subject=subject, body=body)
        provider_name = "smtp"
    elif channel == "sms":
        result = _send_sms(user=user, body=body)
        status = result.get("status", "failed")
        provider_name = result.get("provider", "unknown")
    elif channel == "whatsapp":
        result = _send_whatsapp(user=user, body=body)
        status = result.get("status", "failed")
        provider_name = result.get("provider", "unknown")
    elif channel == "rcs":
        result = _send_rcs(user=user, body=body)
        status = result.get("status", "failed")
        provider_name = result.get("provider", "unknown")
    else:
        status = "failed"

    DeliveryLog.objects.create(
        notification=notification,
        channel=channel,
        status=status,
        provider=provider_name,
        external_id=context.get("external_id", ""),
        sent_at=timezone.now() if status in ("sent", "delivered") else None,
    )

    NotificationAudit.objects.create(
        notification=notification,
        action="dispatched" if status in ("sent", "delivered") else "failed",
        channel=channel,
        detail=f"Provider: {provider_name}" if provider_name else "",
    )


def _send_email(*, user, subject: str, body: str) -> str:
    from django.core.mail import send_mail
    from django.conf import settings as dj_settings

    email = getattr(getattr(user, "khata_profile", None), "mobile", None)
    if hasattr(user, "email") and user.email:
        email = user.email

    if not email:
        return "failed"

    try:
        send_mail(
            subject=subject,
            message=body,
            from_email=getattr(dj_settings, "DEFAULT_FROM_EMAIL", "no-reply@example.com"),
            recipient_list=[email],
            fail_silently=True,
        )
        return "sent"
    except Exception:
        return "failed"


def _send_sms(*, user, body: str) -> dict:
    from sms_center.sms_service import send_sms

    mobile = getattr(getattr(user, "khata_profile", None), "mobile", None) or getattr(user, "mobile", None)
    if not mobile:
        return {"status": "failed", "provider": "none", "reason": "No mobile number"}

    try:
        result = send_sms(mobile=mobile, text_message=body, purpose="notification")
        return {
            "status": "sent" if result.get("ok") else "failed",
            "provider": result.get("provider", "unknown"),
            "external_id": result.get("message_id", ""),
            "reason": result.get("error", "") if not result.get("ok") else "",
        }
    except Exception as exc:
        return {"status": "failed", "provider": "unknown", "reason": str(exc)}


def _send_whatsapp(*, user, body: str) -> dict:
    from whatsapp.api_connector import send_whatsapp_message

    mobile = getattr(getattr(user, "khata_profile", None), "mobile", None) or getattr(user, "mobile", None)
    if not mobile:
        return {"status": "failed", "provider": "none", "reason": "No mobile number"}

    try:
        result = send_whatsapp_message(
            phone_number=mobile,
            message=body,
        )
        return {
            "status": "sent" if result.get("success", True) else "failed",
            "provider": result.get("provider", "unknown"),
            "external_id": result.get("message_id", ""),
            "reason": result.get("error", "") if not result.get("success", True) else "",
        }
    except Exception as exc:
        return {"status": "failed", "provider": "unknown", "reason": str(exc)}


def _send_rcs(*, user, body: str) -> dict:
    from smart_dashboard.models import DeliveryLog
    from wallet.rcs_billing import dispatch_rcs_message

    res = dispatch_rcs_message(
        owner=user,
        to=getattr(user, "username", "recipient"),
        message_type="text",
        body=body,
        provider="google_rbm",
    )

    DeliveryLog.objects.create(
        notification=None,
        channel="rcs",
        status="skipped" if res.get("status") == "not_configured" else "failed",
        failure_reason=res.get("error", "RCS provider not configured"),
    )
    return {
        "status": res.get("status", "skipped"),
        "provider": res.get("provider", "google_rbm"),
        "error": res.get("error", ""),
    }


def _get_user_employee_profile(user):
    """Return the user's EmployeeProfile via ``workforce_profile`` reverse relation."""
    if user is None or not getattr(user, "is_authenticated", False):
        return None
    EmployeeProfile = apps.get_model("platform_workforce", "EmployeeProfile")
    try:
        return user.workforce_profile
    except Exception:
        try:
            return EmployeeProfile.objects.filter(user=user, is_active=True).first()
        except Exception:
            return None


def _is_manager_or_admin(user) -> bool:
    """RBAC check: True if the user is an admin/super-admin (can view team data)."""
    if user is None or not getattr(user, "is_authenticated", False):
        return False
    if getattr(user, "is_superuser", False):
        return True
    try:
        from accounts.roles import Role, get_user_role
        return get_user_role(user) >= Role.ADMIN
    except Exception:
        return getattr(user, "is_staff", False)


def _get_visible_employee_ids(user, tenant=None) -> list:
    """Return employee IDs visible to the user under RBAC rules."""
    EmployeeProfile = apps.get_model("platform_workforce", "EmployeeProfile")
    profile = _get_user_employee_profile(user)
    if profile is None:
        return []

    own_id = profile.id
    if _is_manager_or_admin(user):
        visible_ids = [own_id]
        if tenant is not None:
            visible_ids += list(
                EmployeeProfile.objects.filter(
                    tenant=tenant,
                    is_active=True,
                    reporting_manager=user,
                ).values_list("id", flat=True)
            )
        else:
            visible_ids += list(
                EmployeeProfile.objects.filter(
                    is_active=True,
                    reporting_manager=user,
                ).values_list("id", flat=True)
            )
        return visible_ids

    return [own_id]


def _get_leave_summary(user) -> dict:
    """Return today / pending / upcoming leave counts visible to the user."""
    LeaveRequest = apps.get_model("platform_workforce", "LeaveRequest")
    today = timezone.localdate()

    profile = _get_user_employee_profile(user)
    if profile is None:
        return {"today": 0, "pending": 0, "upcoming": 0, "details": []}

    visible_ids = _get_visible_employee_ids(user, getattr(profile, "tenant", None))

    base_qs = LeaveRequest.objects.filter(
        tenant=profile.tenant,
        employee_id__in=visible_ids,
    )

    today_leaves = list(
        base_qs.filter(
            starts_on__lte=today,
            ends_on__gte=today,
            status="completed",
        )
        .select_related("employee__user")
        .order_by("starts_on")[:5]
    )
    pending_leaves = list(
        base_qs.filter(
            status__in=["review", "approval"],
        )
        .select_related("employee__user")
        .order_by("status", "starts_on")[:5]
    )
    upcoming_leaves = list(
        base_qs.filter(
            starts_on__gt=today,
            status__in=["review", "approval", "completed"],
        )
        .select_related("employee__user")
        .order_by("starts_on")[:5]
    )

    def _serialize(leave):
        emp = getattr(leave, "employee", None)
        emp_user = getattr(emp, "user", None) if emp else None
        return {
            "id": str(leave.id),
            "employee": (
                emp_user.get_full_name() or emp_user.username
                if emp_user
                else getattr(emp, "employee_code", "")
            ),
            "leave_type": leave.leave_type,
            "starts_on": leave.starts_on.isoformat() if leave.starts_on else None,
            "ends_on": leave.ends_on.isoformat() if leave.ends_on else None,
            "days": (
                (leave.ends_on - leave.starts_on).days + 1
                if leave.starts_on and leave.ends_on
                else 0
            ),
            "status": leave.status,
            "reason": leave.reason,
        }

    return {
        "today": len(today_leaves),
        "pending": base_qs.filter(status__in=["review", "approval"]).count(),
        "upcoming": base_qs.filter(
            starts_on__gt=today,
            status__in=["review", "approval", "completed"],
        ).count(),
        "details": {
            "today_leaves": [_serialize(l) for l in today_leaves],
            "pending_leaves": [_serialize(l) for l in pending_leaves],
            "upcoming_leaves": [_serialize(l) for l in upcoming_leaves],
        },
    }


def _get_today_business_events(user) -> list:
    """Return a time-sorted list of today's business events (RBAC-aware)."""
    events = []
    today = timezone.localdate()
    now = timezone.now()

    profile = _get_user_employee_profile(user)
    tenant = getattr(profile, "tenant", None)
    visible_ids = _get_visible_employee_ids(user, tenant) if profile else [None]

    CalendarEvent = apps.get_model("smart_dashboard", "CalendarEvent")
    StaffTask = apps.get_model("platform_workforce", "StaffTask")
    LeaveRequest = apps.get_model("platform_workforce", "LeaveRequest")
    Announcement = apps.get_model("platform_workforce", "Announcement")

    try:
        for ev in CalendarEvent.objects.filter(
            user=user,
            start_datetime__date=today,
        ).order_by("start_datetime"):
            ev_time = ev.start_datetime
            events.append({
                "type": "reminder" if ev.is_reminder else "calendar",
                "icon": "bi bi-alarm" if ev.is_reminder else "bi bi-calendar-event",
                "title": ev.title,
                "description": ev.description,
                "time": ev_time.isoformat() if ev_time else now.isoformat(),
                "badge": "reminder" if ev.is_reminder else "event",
                "source_url": "" if ev.is_reminder else "",
            })
    except Exception:
        pass

    try:
        for task in StaffTask.objects.filter(
            tenant=tenant,
            assignee_id__in=visible_ids,
            due_at__date=today,
            is_active=True,
        ).exclude(status__in=["completed", "cancelled"]).order_by("due_at"):
            task_time = task.due_at
            is_overdue = task_time is not None and task_time < now
            events.append({
                "type": "task",
                "icon": "bi bi-exclamation-triangle" if is_overdue else "bi bi-kanban",
                "title": task.title,
                "description": task.description,
                "time": task_time.isoformat() if task_time else now.isoformat(),
                "badge": "overdue" if is_overdue else task.status,
                "priority": task.priority,
            })
    except Exception:
        pass

    try:
        for leave in LeaveRequest.objects.filter(
            tenant=tenant,
            employee_id__in=visible_ids,
            starts_on__lte=today,
            ends_on__gte=today,
            status="completed",
            is_active=True,
        ).select_related("employee__user"):
            emp = getattr(leave, "employee", None)
            emp_user = getattr(emp, "user", None) if emp else None
            emp_name = (
                emp_user.get_full_name() or emp_user.username
                if emp_user
                else getattr(emp, "employee_code", "")
            )
            events.append({
                "type": "leave",
                "icon": "bi bi-door-open",
                "title": f"{emp_name} on leave",
                "description": f"{leave.leave_type} ({leave.starts_on} to {leave.ends_on})",
                "time": f"{leave.starts_on}T00:00:00" if leave.starts_on else now.isoformat(),
                "badge": "leave",
                "employee": emp_name,
                "leave_type": leave.leave_type,
            })
    except Exception:
        pass

    try:
        if tenant is not None:
            for ann in Announcement.objects.filter(
                tenant=tenant,
                published_at__date=today,
                is_active=True,
            ).order_by("-published_at"):
                ann_time = ann.published_at
                events.append({
                    "type": "announcement",
                    "icon": "bi bi-megaphone",
                    "title": ann.title,
                    "description": ann.message,
                    "time": ann_time.isoformat() if ann_time else now.isoformat(),
                    "badge": "important",
                    "created_by": (
                        ann.created_by.get_full_name()
                        if ann.created_by and hasattr(ann.created_by, "get_full_name")
                        else None
                    ),
                })
    except Exception:
        pass

    events.sort(key=lambda e: e.get("time", ""))
    return events


def get_dashboard_data(user):
    from datetime import date, datetime, timedelta
    from django.utils import timezone

    from notifications.models import Notification
    from smart_dashboard.models import Holiday, CalendarEvent, SmartDashboardWidget, Festival

    today = timezone.localdate()

    unread_notifications = list(
        Notification.objects.filter(recipient=user, read_at__isnull=True)
        .order_by("-created_at")[:10]
    )
    unread_count = Notification.objects.filter(recipient=user, read_at__isnull=True).count()

    recent_notifications = list(
        Notification.objects.filter(recipient=user)
        .order_by("-created_at")[:20]
    )

    user_company = _get_user_company(user)

    upcoming_holidays = list(
        Holiday.objects.filter(
            models.Q(is_national=True, company__isnull=True)
            | models.Q(company=None),
            date__gte=today,
            is_active=True,
        )
        .order_by("date")[:5]
    )

    user_holidays = list(
        Holiday.objects.filter(
            date__gte=today,
            is_active=True,
        )
        .order_by("date")[:5]
    )

    upcoming_events = list(
        CalendarEvent.objects.filter(
            user=user,
            start_datetime__gte=timezone.now(),
        )
        .order_by("start_datetime")[:10]
    )

    upcoming_festivals = list(
        Festival.objects.filter(
            models.Q(company__isnull=True) | models.Q(company=user_company),
            date__gte=today,
            is_active=True,
        )
        .order_by("date")[:5]
    )

    widgets = list(
        SmartDashboardWidget.objects.filter(
            user=user,
            is_enabled=True,
        )
        .order_by("position")
    )

    enabled_widget_types = [w.widget_type for w in widgets]
    if not enabled_widget_types:
        enabled_widget_types = ["notifications", "holiday", "calendar"]

    from khataapp.models import UserProfile

    try:
        profile = user.khata_profile
        business_name = profile.business_name or ""
        full_name = profile.full_name or ""
        mobile = profile.mobile or ""
        plan = getattr(profile, "plan", None)
        plan_name = plan.name if plan else "Free"
        profile_picture_url = ""
        if profile.profile_picture:
            profile_picture_url = profile.profile_picture.url
    except UserProfile.DoesNotExist:
        business_name = ""
        full_name = user.get_full_name() or user.username
        mobile = getattr(user, "mobile", "")
        plan_name = "Free"
        profile_picture_url = ""

    leave_summary = _get_leave_summary(user)
    today_events = _get_today_business_events(user)

    return {
        "unread_notifications": unread_notifications,
        "unread_count": unread_count,
        "recent_notifications": recent_notifications,
        "upcoming_holidays": upcoming_holidays,
        "upcoming_events": upcoming_events,
        "upcoming_festivals": upcoming_festivals,
        "enabled_widget_types": enabled_widget_types,
        "dashboard_widgets": widgets,
        "profile_info": {
            "full_name": full_name,
            "business_name": business_name,
            "mobile": mobile,
            "plan_name": plan_name,
            "profile_picture_url": profile_picture_url,
        },
        "weather": get_weather_widget(user),
        "leave_summary": leave_summary,
        "today_events": today_events,
    }


def get_weather_widget(user) -> dict:
    """Return the weather widget payload for the dashboard.

    Never calls the weather API directly from the frontend — this
    service method is invoked server-side and the result is rendered
    into the dashboard template.
    """
    from smart_dashboard.weather.service import get_default_service
    from smart_dashboard.weather.providers._base import WeatherUnavailableError

    try:
        latitude, longitude, location = _resolve_weather_location(user)
    except Exception:
        latitude, longitude, location = None, None, ""

    if latitude is None or longitude is None:
        return {
            "available": False,
            "error": "Weather unavailable",
            "weather": None,
        }

    service = get_default_service()
    try:
        data = service.get_weather(
            latitude=latitude,
            longitude=longitude,
            location=location,
        )
        return {
            "available": True,
            "error": None,
            "weather": data.to_dict(),
        }
    except WeatherUnavailableError:
        return {
            "available": False,
            "error": "Weather unavailable",
            "weather": None,
        }


def _resolve_weather_location(user):
    """Resolve the user's weather location.

    Returns ``(latitude, longitude, location_name)``.  Falls back to
    configured defaults when the user has no explicit location set.
    """
    from django.conf import settings

    default_lat = float(getattr(settings, "WEATHER_DEFAULT_LATITUDE", 26.4499))
    default_lon = float(getattr(settings, "WEATHER_DEFAULT_LONGITUDE", 80.3319))
    default_name = getattr(settings, "WEATHER_DEFAULT_LOCATION", "Kanpur")

    # Allow the user's company profile to override the location.
    try:
        profile = getattr(user, "khata_profile", None) or getattr(user, "userprofile", None)
        if profile:
            company = getattr(profile, "company", None)
            if company:
                city = getattr(company, "city", None) or getattr(company, "location", None)
                if city:
                    return default_lat, default_lon, str(city)
    except Exception:
        pass

    return default_lat, default_lon, default_name
