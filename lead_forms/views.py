"""
lead_forms/views.py — Phase 8 API ViewSets + Public Form View
"""
from __future__ import annotations

import logging

from django.shortcuts import get_object_or_404, render
from rest_framework import permissions, serializers as drf_serializers, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from .models import LeadForm, LeadFormField, LeadFormSubmission
from .services import generate_embed_code, generate_qr_code, submit_form

logger = logging.getLogger(__name__)


def _company(user):
    return getattr(getattr(user, "userprofile", None), "company", None)


class LeadFormPermission(permissions.BasePermission):
    action_keys = {
        "list": "form.view", "retrieve": "form.view", "create": "form.create",
        "update": "form.edit", "partial_update": "form.edit", "destroy": "form.edit",
        "embed_code": "form.view", "qr_code": "form.manage", "submissions": "submission.view", "fields": "form.view",
    }

    def has_permission(self, request, view):
        user = request.user
        if not user or not user.is_authenticated:
            return False
        if user.is_superuser or user.is_staff:
            return True
        key = self.action_keys.get(getattr(view, "action", "list"), "form.view")
        try:
            if not user.has_permission(key):
                return False
            from enterprise_control.abac_service import get_effective_abac_decision
            return get_effective_abac_decision("allow", user, key).final_decision == "allow"
        except Exception:
            return False


# ─── Serializers ──────────────────────────────────────────────────────────────

class LeadFormFieldSerializer(drf_serializers.ModelSerializer):
    class Meta:
        model  = LeadFormField
        fields = [
            "id", "form", "label", "placeholder", "help_text",
            "field_type", "field_name", "required", "options",
            "default_value", "validation_regex", "validation_error",
            "conditional_logic", "order", "created_at",
        ]
        read_only_fields = ["created_at"]


class LeadFormSubmissionSerializer(drf_serializers.ModelSerializer):
    class Meta:
        model  = LeadFormSubmission
        fields = [
            "id", "form", "lead", "data",
            "utm_source", "utm_medium", "utm_campaign", "utm_content", "utm_term",
            "referrer", "ip_address", "is_duplicate", "submitted_at",
        ]
        read_only_fields = fields


class LeadFormSerializer(drf_serializers.ModelSerializer):
    fields_count       = drf_serializers.SerializerMethodField()
    submissions_count  = drf_serializers.IntegerField(read_only=True)
    public_url         = drf_serializers.CharField(read_only=True)
    api_endpoint       = drf_serializers.CharField(read_only=True)

    class Meta:
        model  = LeadForm
        fields = [
            "id", "company", "created_by", "campaign",
            "name", "description", "form_key", "is_active",
            "thank_you_message", "redirect_url",
            "whatsapp_button", "whatsapp_number",
            "auto_assign_to", "auto_assign_team",
            "auto_response_enabled", "auto_response_template",
            "brand_color", "background_color", "custom_css",
            "track_utm", "webhook_url",
            "submissions_count", "fields_count",
            "public_url", "api_endpoint",
            "created_at", "updated_at",
        ]
        read_only_fields = ["created_by", "form_key", "submissions_count", "public_url", "api_endpoint", "created_at", "updated_at"]

    def get_fields_count(self, obj):
        return obj.fields.count()


# ─── ViewSets ─────────────────────────────────────────────────────────────────

class LeadFormViewSet(viewsets.ModelViewSet):
    """
    Full CRUD for Lead Forms + extra actions:
      GET  /api/lead-forms/{id}/embed_code/   — HTML embed snippet
      GET  /api/lead-forms/{id}/qr_code/      — QR code PNG (base64)
      GET  /api/lead-forms/{id}/submissions/  — list submissions
      POST /api/lead-forms/{key}/submit/      — submit via form_key (public)
    """
    queryset = LeadForm.objects.prefetch_related("fields").all()
    serializer_class   = LeadFormSerializer
    permission_classes = [LeadFormPermission]

    def get_queryset(self):
        qs   = super().get_queryset()
        user = self.request.user
        if user.is_superuser:
            return qs
        return qs.filter(company=_company(user))

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user, company=_company(self.request.user))

    @action(detail=True, methods=["get"], url_path="embed-code")
    def embed_code(self, request, pk=None):
        form = self.get_object()
        return Response({"embed_code": generate_embed_code(form)})

    @action(detail=True, methods=["get"], url_path="qr-code")
    def qr_code(self, request, pk=None):
        import base64
        form = self.get_object()
        png  = generate_qr_code(form)
        return Response({"qr_base64": base64.b64encode(png).decode() if png else None,
                         "public_url": form.public_url})

    @action(detail=True, methods=["get"])
    def submissions(self, request, pk=None):
        form = self.get_object()
        qs   = LeadFormSubmission.objects.filter(form=form).select_related("lead").order_by("-submitted_at")
        page = self.paginate_queryset(qs)
        if page is not None:
            return self.get_paginated_response(LeadFormSubmissionSerializer(page, many=True).data)
        return Response(LeadFormSubmissionSerializer(qs, many=True).data)

    @action(detail=True, methods=["get"])
    def fields(self, request, pk=None):
        form   = self.get_object()
        fields = form.fields.order_by("order")
        return Response(LeadFormFieldSerializer(fields, many=True).data)


class LeadFormFieldViewSet(viewsets.ModelViewSet):
    queryset           = LeadFormField.objects.all()
    serializer_class   = LeadFormFieldSerializer
    permission_classes = [LeadFormPermission]

    def get_queryset(self):
        qs   = super().get_queryset()
        user = self.request.user
        if user.is_superuser:
            return qs
        return qs.filter(form__company=_company(user))


class LeadFormSubmissionViewSet(viewsets.ReadOnlyModelViewSet):
    queryset           = LeadFormSubmission.objects.select_related("form", "lead").all()
    serializer_class   = LeadFormSubmissionSerializer
    permission_classes = [LeadFormPermission]

    def get_queryset(self):
        qs   = super().get_queryset()
        user = self.request.user
        if user.is_superuser:
            return qs
        qs = qs.filter(form__company=_company(user))
        form_id = self.request.query_params.get("form")
        if form_id:
            qs = qs.filter(form_id=form_id)
        return qs


# ─── Public Form Views ────────────────────────────────────────────────────────

def public_form_view(request, form_key):
    """Render a public lead form (no auth required)."""
    form = get_object_or_404(LeadForm, form_key=form_key, is_active=True)
    submitted = False
    errors    = {}

    if request.method == "POST":
        data = dict(request.POST)
        data = {k: v[0] if isinstance(v, list) and len(v) == 1 else v for k, v in data.items()}
        data.pop("csrfmiddlewaretoken", None)

        # Inject UTM from GET params if present
        for utm_key in ("utm_source", "utm_medium", "utm_campaign", "utm_content", "utm_term"):
            if utm_key not in data and request.GET.get(utm_key):
                data[utm_key] = request.GET.get(utm_key)

        result = submit_form(form=form, data=data, request=request)
        errors = result.get("errors", {})

        if not errors:
            submitted = True
            if form.redirect_url:
                from django.shortcuts import redirect
                return redirect(form.redirect_url)

    context = {
        "form":      form,
        "fields":    form.fields.order_by("order"),
        "submitted": submitted,
        "errors":    errors,
        "utm_params": {k: request.GET.get(k, "") for k in
                       ("utm_source", "utm_medium", "utm_campaign", "utm_content", "utm_term")},
    }
    return render(request, "lead_forms/public_form.html", context)
