"""
Universal Language & Localization API Views for JaisTech ERP / Billentra (Phase 13D-2).

Provides standard REST/JSON endpoints for:
1. GET /api/v1/locale/config/ — Retrieves current language, supported languages, text direction, and fallback.
2. POST /api/v1/locale/preference/ — Updates authenticated user preference (SettingValue) or session language.
3. GET /api/v1/locale/catalogs/health/ — Read-only catalog health check for admin / audit.
"""

import json
from django.http import JsonResponse, HttpResponseBadRequest
from django.views.decorators.http import require_http_methods
from django.views.decorators.csrf import csrf_exempt
from django.contrib.auth.decorators import login_required
from core_settings.locale_service import (
    get_language_configuration,
    set_user_language_preference,
    is_supported_language,
    resolve_request_language,
)
from core_settings.catalog_health_service import get_all_catalog_health


@require_http_methods(["GET"])
def api_language_config_view(request):
    """
    Returns the complete language configuration for the requesting client.
    Supports anonymous, browser, mobile, and authenticated users.
    """
    config = get_language_configuration(request)
    return JsonResponse({"status": "success", "data": config}, status=200)


@require_http_methods(["POST"])
def api_set_language_preference_view(request):
    """
    Updates the language preference for the caller.
    If authenticated, updates SettingValue ('user_language') and sets session/cookie.
    If anonymous, sets session and response cookie.
    """
    lang_code = None
    if request.content_type == "application/json":
        try:
            payload = json.loads(request.body.decode("utf-8"))
            lang_code = payload.get("language")
        except Exception:
            return HttpResponseBadRequest("Invalid JSON body.")
    else:
        lang_code = request.POST.get("language")

    if not lang_code:
        return JsonResponse({"status": "error", "message": "Missing 'language' parameter."}, status=400)

    clean_code = str(lang_code).strip().split("-")[0].lower()
    if not is_supported_language(clean_code):
        return JsonResponse(
            {"status": "error", "message": f"Language '{lang_code}' is unsupported or disabled."},
            status=400,
        )

    # 1. Update session
    if hasattr(request, "session"):
        request.session["django_language"] = clean_code

    # 2. Update persistent user SettingValue if authenticated
    persisted_user = False
    if request.user and request.user.is_authenticated:
        persisted_user = set_user_language_preference(request.user, clean_code)

    response = JsonResponse({
        "status": "success",
        "message": f"Language preference set to '{clean_code}'.",
        "current_language": clean_code,
        "persisted_user": persisted_user,
    }, status=200)

    # 3. Set standard Django language cookie
    response.set_cookie("django_language", clean_code, max_age=365*24*60*60, samesite="Lax")
    return response


@require_http_methods(["GET"])
def api_catalog_health_view(request):
    """
    Returns read-only translation catalog health statistics.
    """
    health = get_all_catalog_health()
    return JsonResponse({"status": "success", "catalogs": health}, status=200)


@require_http_methods(["GET"])
def api_regional_profile_view(request):
    """
    Returns regional profile configuration for client apps (Flutter, Web, Mobile).
    Allows client to obtain number format, currency symbols, and date styles.
    """
    from core_settings.regional_formatting import REGIONAL_LOCALE_PROFILES, get_regional_profile
    locale_code = request.GET.get("locale", "en_IN")
    profile = get_regional_profile(locale_code)
    return JsonResponse({
        "status": "success",
        "locale": locale_code,
        "profile": profile,
        "available_locales": list(REGIONAL_LOCALE_PROFILES.keys()),
    }, status=200)


@require_http_methods(["POST"])
def api_regional_format_view(request):
    """
    Formats a raw numerical, currency, or datetime value using the backend formatting engine.
    Ensures identical formatting across web and mobile/Flutter.
    """
    from core_settings.regional_formatting import (
        format_number,
        format_currency,
        format_datetime_regional,
        format_percentage,
        format_measurement_unit,
        format_phone_number,
    )
    payload = {}
    if request.content_type == "application/json":
        try:
            payload = json.loads(request.body.decode("utf-8"))
        except Exception:
            return HttpResponseBadRequest("Invalid JSON body.")
    else:
        payload = request.POST.dict()

    action = payload.get("action")
    locale_code = payload.get("locale", "en_IN")

    if action == "number":
        val = payload.get("value", 0)
        dp = int(payload.get("decimal_places", 2))
        res = format_number(val, locale_code=locale_code, decimal_places=dp)
        return JsonResponse({"status": "success", "formatted": res})

    elif action == "currency":
        val = payload.get("amount", 0)
        curr = payload.get("currency_code", "INR")
        dp = payload.get("decimal_places")
        dp = int(dp) if dp is not None else None
        res = format_currency(val, currency_code=curr, locale_code=locale_code, decimal_places=dp)
        return JsonResponse({"status": "success", "formatted": res, "currency": curr})

    elif action == "datetime":
        val = payload.get("datetime")
        tz = payload.get("timezone", "Asia/Kolkata")
        style = payload.get("style", "medium")
        res = format_datetime_regional(val, target_timezone=tz, format_style=style, locale_code=locale_code)
        return JsonResponse({"status": "success", "formatted": res, "timezone": tz})

    elif action == "unit":
        qty = payload.get("quantity", 0)
        unit = payload.get("unit", "Kg")
        res = format_measurement_unit(qty, unit_code=unit)
        return JsonResponse({"status": "success", "formatted": res})

    elif action == "phone":
        phone = payload.get("phone", "")
        country = payload.get("country", "IN")
        res = format_phone_number(phone, country_code=country)
        return JsonResponse({"status": "success", "formatted": res})

    return JsonResponse({"status": "error", "message": f"Unsupported or missing action '{action}'."}, status=400)


