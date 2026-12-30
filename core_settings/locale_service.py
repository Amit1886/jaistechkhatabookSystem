"""
Universal Multilingual & Localization Service for JaisTech ERP / Billentra.
Updated in Phase 13D-2: Unified 5-Tier Resolution with Registry Integration,
Safe Rejection of Disabled Languages, and Zero Cross-Tenant Leakage.
"""

from typing import Optional, Dict, Any, List
from django.conf import settings
from django.utils.translation import check_for_language, activate, get_language
from core_settings.models import SettingDefinition, SettingValue
from apps.platform.identity.models import Tenant
from core_settings.language_registry import (
    get_registered_language,
    get_enabled_languages,
    is_language_enabled,
    LanguageMeta,
)


SUPPORTED_LANGUAGES = [lang.code for lang in get_enabled_languages()]
DEFAULT_LANGUAGE = getattr(settings, "LANGUAGE_CODE", "en").split("-")[0].lower()


def is_supported_language(lang_code: Optional[str]) -> bool:
    """Returns True only if language code is verified and actively enabled in the registry."""
    if not lang_code:
        return False
    clean = str(lang_code).strip().split("-")[0].lower()
    return is_language_enabled(clean)


def get_user_language_preference(user) -> Optional[str]:
    """
    Returns the user's explicit language preference if set, else None.
    Uses SettingValue (scope='user', key='user_language').
    Strictly tenant/user-scoped to prevent cross-tenant preference leakage.
    """
    if not user or not user.is_authenticated:
        return None
    try:
        val = SettingValue.objects.filter(
            definition__key="user_language",
            owner=user
        ).values_list("value", flat=True).first()
        if val and isinstance(val, str) and is_supported_language(val):
            return val.strip().split("-")[0].lower()
    except Exception:
        pass
    return None


def set_user_language_preference(user, lang_code: str) -> bool:
    """
    Persists the user's explicit language preference.
    Rejects disabled or unverified language codes safely.
    """
    if not user or not user.is_authenticated or not is_supported_language(lang_code):
        return False
    try:
        definition = SettingDefinition.objects.filter(key="user_language").first()
        if not definition:
            return False
        clean = lang_code.strip().split("-")[0].lower()
        SettingValue.objects.update_or_create(
            definition=definition,
            owner=user,
            defaults={"value": clean}
        )
        return True
    except Exception:
        return False


def get_tenant_default_language(tenant: Optional[Tenant]) -> Optional[str]:
    """
    Returns tenant's configured default language from tenant.metadata, else None.
    """
    if not tenant:
        return None
    try:
        meta = tenant.metadata or {}
        lang = meta.get("default_language")
        if lang and is_supported_language(lang):
            return lang.strip().split("-")[0].lower()
    except Exception:
        pass
    return None


def set_tenant_default_language(tenant: Tenant, lang_code: str) -> bool:
    """
    Updates tenant's default language in tenant.metadata without running migrations.
    """
    if not tenant or not is_supported_language(lang_code):
        return False
    try:
        clean = lang_code.strip().split("-")[0].lower()
        meta = dict(tenant.metadata or {})
        meta["default_language"] = clean
        tenant.metadata = meta
        tenant.save(update_fields=["metadata"])
        return True
    except Exception:
        return False


def resolve_request_language(request) -> str:
    """
    Authoritative 5-Tier Preference Resolution Engine:
    Tier 1: Explicit session / cookie preference (django_language)
    Tier 2: Explicit authenticated user preference (SettingValue 'user_language')
    Tier 3: Tenant-level default (Tenant.metadata['default_language'])
    Tier 4: Browser Accept-Language header negotiation
    Tier 5: Configured system fallback ('en')
    """
    # Tier 1: Session & Cookie Preference (Direct interactive user choice)
    if hasattr(request, "session"):
        session_lang = request.session.get("django_language")
        if session_lang and is_supported_language(session_lang):
            return session_lang.split("-")[0].lower()
            
    cookie_name = getattr(settings, "LANGUAGE_COOKIE_NAME", "django_language")
    cookie_lang = request.COOKIES.get(cookie_name)
    if cookie_lang and is_supported_language(cookie_lang):
        return cookie_lang.split("-")[0].lower()

    # Tier 2: Authenticated User Preference
    user = getattr(request, "user", None)
    if user and getattr(user, "is_authenticated", False):
        user_lang = get_user_language_preference(user)
        if user_lang:
            return user_lang

    # Tier 3: Tenant Default Language
    tenant = getattr(request, "tenant", None)
    if tenant:
        tenant_lang = get_tenant_default_language(tenant)
        if tenant_lang:
            return tenant_lang

    # Tier 4: Browser Accept-Language Negotiation
    browser_lang = request.META.get("HTTP_ACCEPT_LANGUAGE")
    if browser_lang:
        for item in browser_lang.split(","):
            code = item.split(";")[0].strip().split("-")[0].lower()
            if is_supported_language(code):
                return code

    # Tier 5: System Fallback
    return DEFAULT_LANGUAGE


def get_language_configuration(request=None) -> Dict[str, Any]:
    """
    Returns full public language configuration for UI, API, and Mobile clients.
    """
    active_code = resolve_request_language(request) if request else DEFAULT_LANGUAGE
    active_meta = get_registered_language(active_code)

    enabled_list = [
        {
            "code": l.code,
            "name": l.name,
            "native_name": l.native_name,
            "direction": l.direction,
            "locale_code": l.locale_code,
            "is_active": (l.code == active_code),
        }
        for l in get_enabled_languages()
    ]

    tenant = getattr(request, "tenant", None) if request else None
    user = getattr(request, "user", None) if request else None

    return {
        "current_language": active_code,
        "direction": active_meta.direction if active_meta else "ltr",
        "fallback_language": DEFAULT_LANGUAGE,
        "supported_languages": enabled_list,
        "tenant_default_language": get_tenant_default_language(tenant),
        "user_preference": get_user_language_preference(user),
    }
