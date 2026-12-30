from __future__ import annotations

import logging
from django.http import JsonResponse
from django.contrib.auth.decorators import login_required
from django.views.decorators.http import require_GET

from core.services.omni_search_service import OmniSearchService

logger = logging.getLogger(__name__)


@login_required
@require_GET
def omni_search_api(request):
    """
    Unified Omni-Search JSON endpoint.
    GET /api/v1/search/?q=<query>&group=<group>&limit=<limit>
    
    Returns structured results grouped across Products, Parties, Documents,
    Payments, and Accounting with context chips and quick action links.
    """
    query = request.GET.get("q", "").strip()
    group = request.GET.get("group", None)
    try:
        limit = min(max(int(request.GET.get("limit", 5)), 1), 20)
    except (ValueError, TypeError):
        limit = 5

    try:
        results = OmniSearchService.search(
            user=request.user,
            query=query,
            limit_per_group=limit,
            target_group=group if group else None,
        )
        return JsonResponse(results, status=200)
    except Exception as e:
        logger.exception("Error executing omni-search for query '%s'", query)
        return JsonResponse(
            {
                "query": query,
                "error": "Failed to execute search query.",
                "total_results": 0,
                "groups": {},
            },
            status=500,
        )
