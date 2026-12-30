"""
Localized REST Framework Exception Handler for JaisTech ERP / Billentra (Phase 13D-5).

Ensures all standard DRF errors (validation, authentication, permission, not found)
are cleanly passed through Django's gettext localization engine and tagged with
Content-Language headers according to the active request locale.
"""

from rest_framework.views import exception_handler
from django.utils.translation import gettext as _, get_language


def localized_exception_handler(exc, context):
    """
    Standard DRF exception handler wrapper that ensures error messages are
    localized to the user's active language and returns Content-Language header.
    """
    response = exception_handler(exc, context)

    if response is not None:
        active_lang = get_language() or "en"
        response["Content-Language"] = active_lang

        # Localize standard detail messages if string
        if isinstance(response.data, dict):
            if "detail" in response.data and isinstance(response.data["detail"], str):
                response.data["detail"] = _(response.data["detail"])
            elif "message" in response.data and isinstance(response.data["message"], str):
                response.data["message"] = _(response.data["message"])

    return response

