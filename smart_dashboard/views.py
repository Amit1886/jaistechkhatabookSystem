from __future__ import annotations

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse, HttpResponse
from django.shortcuts import render, redirect, get_object_or_404
from django.utils import timezone
from django.views.decorators.http import require_POST, require_GET

from notifications.models import Notification
from smart_dashboard.models import (
    Holiday,
    CalendarEvent,
    SmartDashboardWidget,
    UserNotificationPreference,
    NotificationTemplate,
    DeliveryLog,
    NotificationAudit,
    Festival,
)
from smart_dashboard.services import get_dashboard_data


@login_required
def notification_center(request):
    unread_notifications = list(
        Notification.objects.filter(recipient=request.user, read_at__isnull=True)
        .order_by("-created_at")[:50]
    )
    recent_notifications = list(
        Notification.objects.filter(recipient=request.user)
        .order_by("-created_at")[:100]
    )

    unread_count = Notification.objects.filter(
        recipient=request.user, read_at__isnull=True
    ).count()

    return render(
        request,
        "smart_dashboard/notification_center.html",
        {
            "unread_notifications": unread_notifications,
            "recent_notifications": recent_notifications,
            "unread_count": unread_count,
        },
    )


@login_required
@require_GET
def notification_list_api(request):
    notifications = Notification.objects.filter(recipient=request.user).order_by("-created_at")[:50]
    data = [
        {
            "id": n.id,
            "title": n.title,
            "body": n.message,
            "level": n.priority,
            "read_at": n.read_at.isoformat() if n.read_at else None,
            "created_at": n.created_at.isoformat(),
            "data": n.data,
        }
        for n in notifications
    ]
    unread_count = Notification.objects.filter(
        recipient=request.user, read_at__isnull=True
    ).count()
    return JsonResponse({"notifications": data, "unread_count": unread_count})


@login_required
@require_POST
def mark_notification_read(request, notification_id):
    notification = get_object_or_404(
        Notification, id=notification_id, recipient=request.user
    )
    notification.mark_read()
    NotificationAudit.objects.create(
        notification=notification,
        action="read",
        channel="in_app",
        actor=request.user,
    )
    return JsonResponse({"status": "ok"})


@login_required
@require_POST
def mark_all_notifications_read(request):
    Notification.objects.filter(
        recipient=request.user, read_at__isnull=True
    ).update(read_at=timezone.now())
    NotificationAudit.objects.create(
        notification=None,
        action="read",
        channel="in_app",
        actor=request.user,
        detail="Marked all notifications as read",
    )
    return JsonResponse({"status": "ok"})


@login_required
def dashboard_widget_toggle(request, widget_type):
    from django.views.decorators.csrf import csrf_exempt

    widget, created = SmartDashboardWidget.objects.get_or_create(
        user=request.user,
        widget_type=widget_type,
        defaults={"is_enabled": True, "position": 0},
    )
    if not created:
        widget.is_enabled = not widget.is_enabled
        widget.save()
    return JsonResponse({"widget_type": widget_type, "is_enabled": widget.is_enabled})


@login_required
def holiday_list(request):
    today = timezone.localdate()
    holidays = Holiday.objects.filter(date__gte=today).order_by("date")[:50]
    return render(request, "smart_dashboard/holiday_list.html", {"holidays": holidays})


@login_required
def calendar_view(request):
    from datetime import timedelta, datetime
    from calendar import Calendar, monthrange
    from django.db.models import Q

    today = timezone.localdate()

    # Support ?year=YYYY&month=MM navigation
    try:
        year = int(request.GET.get("year", today.year))
        month = int(request.GET.get("month", today.month))
    except (ValueError, TypeError):
        year, month = today.year, today.month

    # Validate month/year
    if month < 1:
        month = 12
        year -= 1
    elif month > 12:
        month = 1
        year += 1

    cal = Calendar(firstweekday=0)  # Monday first
    weeks = cal.monthdayscalendar(year, month)

    # Month name
    month_names = [
        "January", "February", "March", "April", "May", "June",
        "July", "August", "September", "October", "November", "December",
    ]
    month_name = month_names[month - 1] if 1 <= month <= 12 else "Unknown"

    # Build prev/next month/year links
    if month == 1:
        prev_year, prev_month = year - 1, 12
    else:
        prev_year, prev_month = year, month - 1

    if month == 12:
        next_year, next_month = year + 1, 1
    else:
        next_year, next_month = year, month + 1

    # Events for this month (user's own events)
    first_day = datetime(year, month, 1)
    last_day = datetime(year, month, monthrange(year, month)[1], 23, 59, 59)

    events = list(
        CalendarEvent.objects.filter(
            user=request.user,
            start_datetime__gte=first_day,
            start_datetime__lte=last_day,
        )
    )

    # Lifetime perpetual guarantee: auto-populate holidays & festivals for any year
    from smart_dashboard.lifetime_calendar import ensure_lifetime_calendar_data
    ensure_lifetime_calendar_data(year)

    # Holidays for this month (national + company + branch)
    user_company = None
    try:
        profile = getattr(request.user, "khata_profile", None)
        if profile:
            user_company = getattr(profile, "company", None)
    except Exception:
        pass

    holiday_q = Q(is_active=True, date__year=year, date__month=month)
    if user_company:
        holiday_q &= Q(
            Q(holiday_type="national", company__isnull=True)
            | Q(holiday_type="company", company=user_company)
            | Q(holiday_type="state", company__isnull=True)
            | Q(holiday_type="branch", company=user_company)
        )
    else:
        holiday_q &= Q(holiday_type="national", company__isnull=True)

    holidays = list(Holiday.objects.filter(holiday_q).order_by("date"))

    # Festivals for this month
    festival_q = Q(is_active=True, date__year=year, date__month=month)
    if user_company:
        festival_q &= Q(
            Q(company__isnull=True)
            | Q(company=user_company)
        )
    else:
        festival_q &= Q(company__isnull=True)

    festivals = list(Festival.objects.filter(festival_q).order_by("date"))

    # Weekday names
    weekday_names = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]

    import json
    holidays_json = json.dumps([
        {
            "name": h.name,
            "date": h.date.strftime("%Y-%m-%d"),
            "day": h.date.day,
            "type": h.holiday_type,
            "display_type": h.get_holiday_type_display(),
            "description": getattr(h, "description", "") or "",
        }
        for h in holidays
    ])

    festivals_json = json.dumps([
        {
            "name": f.name,
            "date": f.date.strftime("%Y-%m-%d"),
            "day": f.date.day,
            "type": f.festival_type,
            "display_type": f.get_festival_type_display(),
            "icon": f.get_icon_class(),
            "description": getattr(f, "description", "") or "",
        }
        for f in festivals
    ])

    events_json = json.dumps([
        {
            "title": e.title,
            "date": e.start_datetime.strftime("%Y-%m-%d"),
            "day": e.start_datetime.day,
            "time": e.start_datetime.strftime("%I:%M %p"),
            "color": getattr(e, "color", "#16a34a"),
            "is_reminder": getattr(e, "is_reminder", False),
            "description": getattr(e, "description", "") or "",
        }
        for e in events
    ])

    return render(
        request,
        "smart_dashboard/calendar_view.html",
        {
            "year": year,
            "month": month,
            "month_name": month_name,
            "weeks": weeks,
            "today": today,
            "prev_year": prev_year,
            "prev_month": prev_month,
            "next_year": next_year,
            "next_month": next_month,
            "events": events,
            "holidays": holidays,
            "festivals": festivals,
            "holidays_json": holidays_json,
            "festivals_json": festivals_json,
            "events_json": events_json,
            "weekday_names": weekday_names,
        },
    )


@login_required
def notification_preferences(request):
    pref, created = UserNotificationPreference.objects.get_or_create(user=request.user)
    if request.method == "POST":
        pref.email_notifications = request.POST.get("email_notifications") == "on"
        pref.sms_notifications = request.POST.get("sms_notifications") == "on"
        pref.whatsapp_notifications = request.POST.get("whatsapp_notifications") == "on"
        pref.browser_notifications = request.POST.get("browser_notifications") == "on"
        pref.in_app_notifications = request.POST.get("in_app_notifications") == "on"
        pref.rcs_notifications = request.POST.get("rcs_notifications") == "on"
        pref.quiet_hours_start = request.POST.get("quiet_hours_start") or None
        pref.quiet_hours_end = request.POST.get("quiet_hours_end") or None
        pref.save()
        messages.success(request, "Notification preferences updated.")
        return redirect("smart_dashboard:notification_preferences")

    return render(
        request,
        "smart_dashboard/notification_preferences.html",
        {"preference": pref},
    )


@login_required
def dashboard_data_api(request):
    data = get_dashboard_data(request.user)
    notifications = [
        {
            "id": n.id,
            "title": n.title,
            "body": n.body,
            "level": n.level,
            "read_at": n.read_at.isoformat() if n.read_at else None,
            "created_at": n.created_at.isoformat(),
            "data": n.data,
        }
        for n in data["recent_notifications"]
    ]
    holidays = [
        {
            "id": h.id,
            "name": h.name,
            "date": h.date.isoformat(),
            "is_national": h.is_national,
            "holiday_type": h.holiday_type,
            "is_active": h.is_active,
            "description": h.description,
        }
        for h in data["upcoming_holidays"]
    ]
    festivals = [
        {
            "id": f.id,
            "name": f.name,
            "date": f.date.isoformat(),
            "festival_type": f.festival_type,
            "icon_category": f.icon_category,
            "is_active": f.is_active,
            "description": f.description,
        }
        for f in data["upcoming_festivals"]
    ]
    events = [
        {
            "id": e.id,
            "title": e.title,
            "description": e.description,
            "start_datetime": e.start_datetime.isoformat(),
            "end_datetime": e.end_datetime.isoformat(),
            "is_reminder": e.is_reminder,
            "color": e.color,
        }
        for e in data["upcoming_events"]
    ]

    return JsonResponse(
        {
            "unread_count": data["unread_count"],
            "notifications": notifications,
            "holidays": holidays,
            "festivals": festivals,
            "events": events,
            "enabled_widget_types": data["enabled_widget_types"],
            "profile_info": data["profile_info"],
            "weather": data.get("weather"),
            "leave_summary": data.get("leave_summary", {}),
            "today_events": data.get("today_events", []),
        }
    )


@login_required
@require_GET
def weather_api(request):
    """Return the current weather for the requesting user.

    Never calls the weather API directly from the frontend — this
    endpoint is the single server-side entry point.  The result is
    cached so subsequent page refreshes do not trigger another API
    call.
    """
    from smart_dashboard.services import get_weather_widget

    widget = get_weather_widget(request.user)
    return JsonResponse(widget)


@login_required
@require_GET
def weather_refresh_api(request):
    """Force a refresh of the weather cache and return fresh data."""
    from smart_dashboard.weather.service import get_default_service
    from smart_dashboard.weather.providers._base import WeatherUnavailableError
    from smart_dashboard.services import _resolve_weather_location

    try:
        latitude, longitude, location = _resolve_weather_location(request.user)
    except Exception:
        latitude, longitude, location = None, None, ""

    if latitude is None or longitude is None:
        return JsonResponse(
            {"available": False, "error": "Weather unavailable", "weather": None}
        )

    service = get_default_service()
    try:
        data = service.get_weather(
            latitude=latitude,
            longitude=longitude,
            location=location,
            force_refresh=True,
        )
        return JsonResponse(
            {"available": True, "error": None, "weather": data.to_dict()}
        )
    except WeatherUnavailableError:
        return JsonResponse(
            {"available": False, "error": "Weather unavailable", "weather": None}
        )
