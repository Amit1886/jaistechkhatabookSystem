"""
Universal Multilingual & Localization Middleware for JaisTech ERP / Billentra.

Runs after AuthenticationMiddleware & TenantBootstrapMiddleware.
Activates the language resolved by `locale_service.resolve_request_language`:
1. Explicit authenticated user preference (`SettingValue` for `user_language`)
2. Tenant default language (`Tenant.metadata['default_language']`)
3. Request session / cookie (`django_language`)
4. Browser Accept-Language header
5. Fallback ('en')
"""

from django.utils.deprecation import MiddlewareMixin
from django.utils.translation import activate, get_language
from core_settings.locale_service import resolve_request_language


class UniversalLocaleMiddleware(MiddlewareMixin):
    def process_request(self, request):
        # 1. If user is not yet authenticated on API calls, attempt JWT auth early
        if (request.path or "").startswith("/api/") or (request.path or "").startswith("/settings/api/"):
            user = getattr(request, "user", None)
            if not user or not getattr(user, "is_authenticated", False):
                try:
                    from rest_framework_simplejwt.authentication import JWTAuthentication
                    authenticator = JWTAuthentication()
                    auth = authenticator.authenticate(request)
                    if auth:
                        request.user, request.auth = auth
                except Exception:
                    pass

        # 2. Resolve preferred language using 5-tier resolution
        lang = resolve_request_language(request)
        if lang:
            activate(lang)
            request.LANGUAGE_CODE = lang

            # Sync session/cookie preference back to user SettingValue if authenticated and mismatched
            user = getattr(request, "user", None)
            if user and getattr(user, "is_authenticated", False):
                cookie_name = "django_language"
                cookie_lang = request.COOKIES.get(cookie_name)
                session_lang = request.session.get(cookie_name) if hasattr(request, "session") else None
                explicit_active = cookie_lang or session_lang
                if explicit_active and explicit_active != getattr(user, "_synced_lang", None):
                    from core_settings.locale_service import is_supported_language, set_user_language_preference
                    if is_supported_language(explicit_active):
                        set_user_language_preference(user, explicit_active)
                        user._synced_lang = explicit_active

    def process_response(self, request, response):
        # Ensure Content-Language header reflects active language
        lang = getattr(request, 'LANGUAGE_CODE', None) or get_language()
        if lang and 'Content-Language' not in response:
            response['Content-Language'] = lang
        return response


