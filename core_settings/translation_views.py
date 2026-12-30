"""
Universal Translation Factory Review Views & API for JaisTech ERP / Billentra (Phase 13D-3).

Provides:
1. Web Portal Review Dashboard: /settings/translations/
2. REST API:
   - GET  /settings/api/translations/list/ (filter by lang, status, search, category)
   - POST /settings/api/translations/approve/ (requires staff/superuser)
   - POST /settings/api/translations/reject/ (requires staff/superuser)
   - POST /settings/api/translations/compile/ (compiles approved strings)
"""

import json
from django.shortcuts import render
from django.http import JsonResponse, HttpResponseBadRequest, HttpResponseForbidden
from django.contrib.auth.decorators import login_required, user_passes_test
from django.views.decorators.http import require_http_methods
from django.conf import settings
from pathlib import Path

from core_settings.translation_factory import (
    TranslationScanner,
    TranslationMemory,
    TranslationWorkflowService,
    SafeCatalogCompiler,
    MANDATORY_GOVERNANCE_GLOSSARY,
)
from core_settings.language_registry import get_enabled_languages, get_all_registered_languages


# Initialize Singleton Factory Services
_SCANNER = TranslationScanner(settings.BASE_DIR)
_MEMORY = TranslationMemory(settings.BASE_DIR / "locale")
_WORKFLOW = TranslationWorkflowService(_SCANNER, _MEMORY)
_COMPILER = SafeCatalogCompiler(settings.BASE_DIR / "locale")

# Pre-seed extracted strings from codebase
_WORKFLOW.extract_and_sync(target_lang="hi")


def is_staff_or_superuser(user):
    return user.is_authenticated and (user.is_staff or user.is_superuser)


@login_required
@user_passes_test(is_staff_or_superuser)
def translation_dashboard_view(request):
    """
    Dedicated Translation Management Interface using existing base.html shell.
    Provides language selection, coverage metrics, status filters, and glossary governance.
    """
    selected_lang = request.GET.get("lang", "hi")
    metrics = _WORKFLOW.get_coverage_metrics(selected_lang)
    enabled_langs = get_enabled_languages()
    all_langs = get_all_registered_languages()

    context = {
        "title": "Universal Translation Factory",
        "selected_lang": selected_lang,
        "metrics": metrics,
        "enabled_languages": enabled_langs,
        "all_languages": all_langs,
        "glossary": MANDATORY_GOVERNANCE_GLOSSARY,
    }
    return render(request, "core_settings/translation_dashboard.html", context)


@require_http_methods(["GET"])
@login_required
@user_passes_test(is_staff_or_superuser)
def api_translation_list_view(request):
    """
    API endpoint returning extracted strings with filtering by status, search, and language.
    """
    lang = request.GET.get("lang", "hi")
    status_filter = request.GET.get("status")
    search_q = request.GET.get("q", "").lower()

    items = []
    for k, record in _WORKFLOW.store.items():
        if k[1] != lang:
            continue
        if status_filter and record.status != status_filter:
            continue
        if search_q and (search_q not in record.original_text.lower() and search_q not in record.approved_translation.lower()):
            continue

        items.append({
            "string_id": record.string_id,
            "original_text": record.original_text,
            "source_app": record.source_app,
            "source_file": record.source_file,
            "line_number": record.line_number,
            "string_type": record.string_type,
            "status": record.status,
            "language_code": record.language_code,
            "draft_translation": record.draft_translation,
            "approved_translation": record.approved_translation,
            "approved_by": record.approved_by,
            "is_financial_or_legal": record.is_financial_or_legal,
        })

    return JsonResponse({
        "status": "success",
        "language": lang,
        "total_count": len(items),
        "strings": items[:150],  # paginate first 150
        "metrics": _WORKFLOW.get_coverage_metrics(lang),
    }, status=200)


@require_http_methods(["POST"])
@login_required
@user_passes_test(is_staff_or_superuser)
def api_translation_approve_view(request):
    """API endpoint to approve a translation."""
    try:
        data = json.loads(request.body.decode("utf-8"))
        string_id = data.get("string_id")
        lang = data.get("language", "hi")
        approved_text = data.get("approved_translation")
    except Exception:
        return HttpResponseBadRequest("Invalid JSON.")

    success, msg = _WORKFLOW.approve_translation(string_id, lang, request.user, approved_text)
    if not success:
        return JsonResponse({"status": "error", "message": msg}, status=400)
    return JsonResponse({"status": "success", "message": msg}, status=200)


@require_http_methods(["POST"])
@login_required
@user_passes_test(is_staff_or_superuser)
def api_translation_reject_view(request):
    """API endpoint to reject a translation."""
    try:
        data = json.loads(request.body.decode("utf-8"))
        string_id = data.get("string_id")
        lang = data.get("language", "hi")
        reason = data.get("reason", "")
    except Exception:
        return HttpResponseBadRequest("Invalid JSON.")

    success, msg = _WORKFLOW.reject_translation(string_id, lang, request.user, reason)
    if not success:
        return JsonResponse({"status": "error", "message": msg}, status=400)
    return JsonResponse({"status": "success", "message": msg}, status=200)


@require_http_methods(["POST"])
@login_required
@user_passes_test(is_staff_or_superuser)
def api_translation_compile_view(request):
    """API endpoint to compile approved translations into production PO/MO."""
    try:
        data = json.loads(request.body.decode("utf-8")) if request.body else {}
        lang = data.get("language", "hi")
    except Exception:
        lang = "hi"

    approved_list = [v for k, v in _WORKFLOW.store.items() if k[1] == lang and v.status == "approved"]
    success, msg = _COMPILER.compile_language_catalog(lang, approved_list)
    if not success:
        return JsonResponse({"status": "error", "message": msg}, status=400)
    return JsonResponse({"status": "success", "message": msg}, status=200)

