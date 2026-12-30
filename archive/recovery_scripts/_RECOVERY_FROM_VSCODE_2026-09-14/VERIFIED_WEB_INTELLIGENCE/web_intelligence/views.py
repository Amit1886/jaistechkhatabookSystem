from __future__ import annotations

from django.conf import settings
from django.core.cache import cache
from django.shortcuts import render
from rest_framework import permissions
from rest_framework.response import Response
from rest_framework.views import APIView

from .serializers import ExtractSerializer, SearchSerializer
from .services.normalize import normalize_extract_response, normalize_search_response
from .services.parallel import ParallelClient, ParallelError


def _rate_limit_key(request, operation: str) -> str:
    user_id = getattr(request.user, "pk", "anonymous")
    return f"web-intelligence:{user_id}:{operation}"


def _within_rate_limit(request, operation: str) -> bool:
    key = _rate_limit_key(request, operation)
    count = cache.get(key, 0)
    if count >= settings.WEB_INTELLIGENCE_RATE_LIMIT:
        return False
    cache.set(key, count + 1, timeout=60)
    return True


class SearchAPIView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        serializer = SearchSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        if not _within_rate_limit(request, "search"):
            return Response({"detail": "Web research rate limit reached. Try again shortly."}, status=429)
        try:
            data = ParallelClient().search(**serializer.validated_data)
        except ParallelError:
            return Response({"detail": "Web research is temporarily unavailable."}, status=503)
        return Response(normalize_search_response(data))


class ExtractAPIView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        serializer = ExtractSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        if not _within_rate_limit(request, "extract"):
            return Response({"detail": "Web research rate limit reached. Try again shortly."}, status=429)
        try:
            data = ParallelClient().extract(**serializer.validated_data)
        except ParallelError:
            return Response({"detail": "Web research is temporarily unavailable."}, status=503)
        return Response(normalize_extract_response(data))


def dashboard(request):
    if not request.user.is_authenticated:
        from django.contrib.auth.views import redirect_to_login

        return redirect_to_login(request.get_full_path())
    return render(request, "web_intelligence/dashboard.html")