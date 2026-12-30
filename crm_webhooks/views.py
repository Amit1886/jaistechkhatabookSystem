from __future__ import annotations

import hashlib
import hmac
import json
import os

from django.core.cache import cache
from django.http import JsonResponse
from django.utils.crypto import constant_time_compare
from django.views import View
from django.views.decorators.csrf import csrf_exempt
from django.utils.decorators import method_decorator

from leads.services import ingest_lead


@method_decorator(csrf_exempt, name="dispatch")
class LeadWebhookView(View):
    """Generic, idempotent webhook entry point for ad platforms and lead forms."""

    platform = "webhook"

    def post(self, request, *args, **kwargs):
        if len(request.body) > 256_000:
            return JsonResponse({"detail": "Payload too large."}, status=413)
        try:
            payload = json.loads(request.body.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            return JsonResponse({"detail": "JSON body required."}, status=400)
        if not isinstance(payload, dict):
            return JsonResponse({"detail": "JSON object required."}, status=400)
        if not self._authenticated(request):
            return JsonResponse({"detail": "Invalid webhook credentials."}, status=401)

        company = self._company(payload)
        if company is None:
            return JsonResponse({"detail": "A valid company_id is required."}, status=400)
        # Lightweight per-company protection; deployments may additionally use the
        # existing reverse-proxy / middleware limits.
        rate_key = f"lead-webhook:{company.pk}:{self.platform}"
        if cache.get(rate_key, 0) >= 120:
            return JsonResponse({"detail": "Rate limit exceeded."}, status=429)
        cache.add(rate_key, 0, 60)
        try:
            cache.incr(rate_key)
        except ValueError:
            pass

        payload.setdefault("source", self.platform)
        lead, created = ingest_lead(company=company, payload=payload, source=self.platform)
        return JsonResponse({"ok": True, "lead_id": lead.pk, "created": created, "status": "created" if created else "merged"}, status=201 if created else 200)

    def _authenticated(self, request):
        api_key = os.getenv("LEAD_WEBHOOK_API_KEY", "")
        secret = os.getenv("LEAD_WEBHOOK_SECRET", "")
        supplied_key = request.headers.get("X-Lead-Api-Key", "")
        supplied_signature = request.headers.get("X-Lead-Signature", "")
        if api_key and constant_time_compare(supplied_key, api_key):
            return True
        if secret and supplied_signature:
            expected = hmac.new(secret.encode(), request.body, hashlib.sha256).hexdigest()
            return constant_time_compare(supplied_signature.removeprefix("sha256="), expected)
        # Never leave a public ingestion endpoint open in production.
        return bool(os.getenv("DEBUG", "").lower() in {"1", "true", "yes"})

    def _company(self, payload):
        from core_settings.models import CompanySettings
        try:
            return CompanySettings.objects.filter(pk=int(payload.get("company_id"))).first()
        except (TypeError, ValueError):
            return None


class FacebookLeadWebhookView(LeadWebhookView):
    platform = "facebook"


class GoogleLeadWebhookView(LeadWebhookView):
    platform = "google"