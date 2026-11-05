"""
landing_pages/views.py — Phase 9 API ViewSets + Public Page View
"""
from __future__ import annotations

import logging

from django.shortcuts import get_object_or_404, render, redirect
from rest_framework import permissions, serializers as drf_serializers, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from .models import LandingPage, LandingPageSection, LandingPageSubmission, LandingPageView
from .services import duplicate_page, extract_utm, submit_from_landing_page, track_view

logger = logging.getLogger(__name__)


def _company(user):
    return getattr(getattr(user, "userprofile", None), "company", None)


# ─── Serializers ──────────────────────────────────────────────────────────────

class LandingPageSectionSerializer(drf_serializers.ModelSerializer):
    section_type_display = drf_serializers.CharField(source="get_section_type_display", read_only=True)

    class Meta:
        model  = LandingPageSection
        fields = [
            "id", "page", "section_type", "section_type_display",
            "order", "is_visible", "config", "lead_form",
            "created_at", "updated_at",
        ]
        read_only_fields = ["created_at", "updated_at", "section_type_display"]


class LandingPageSerializer(drf_serializers.ModelSerializer):
    public_url      = drf_serializers.CharField(read_only=True)
    sections_count  = drf_serializers.SerializerMethodField()
    views_count     = drf_serializers.IntegerField(read_only=True)
    submissions_count = drf_serializers.IntegerField(read_only=True)

    class Meta:
        model  = LandingPage
        fields = [
            "id", "company", "created_by", "campaign",
            "title", "slug", "page_key",
            "meta_title", "meta_description", "meta_keywords",
            "is_published", "published_at",
            "utm_tracking_enabled",
            "brand_color", "background_color", "font_family", "custom_css",
            "views_count", "submissions_count", "sections_count",
            "webhook_url", "redirect_after_submit",
            "public_url",
            "created_at", "updated_at",
        ]
        read_only_fields = [
            "created_by", "page_key", "slug",
            "views_count", "submissions_count",
            "public_url", "sections_count",
            "created_at", "updated_at",
        ]

    def get_sections_count(self, obj):
        return obj.sections.count()


class LandingPageSubmissionSerializer(drf_serializers.ModelSerializer):
    class Meta:
        model  = LandingPageSubmission
        fields = [
            "id", "page", "lead", "lead_form_submission",
            "utm_source", "utm_medium", "utm_campaign", "utm_content", "utm_term",
            "referrer", "gclid", "fbclid",
            "ip_address", "is_duplicate", "submitted_at",
        ]
        read_only_fields = fields


# ─── ViewSets ─────────────────────────────────────────────────────────────────

class LandingPageViewSet(viewsets.ModelViewSet):
    """
    Full CRUD for Landing Pages + actions:
      POST /api/landing-pages/{id}/publish/    — publish page
      POST /api/landing-pages/{id}/unpublish/  — unpublish
      POST /api/landing-pages/{id}/duplicate/  — clone page + sections
      GET  /api/landing-pages/{id}/stats/      — views + submissions analytics
      GET  /api/landing-pages/{id}/sections/   — list sections
    """
    queryset = LandingPage.objects.prefetch_related("sections").all()
    serializer_class   = LandingPageSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        qs   = super().get_queryset()
        user = self.request.user
        if user.is_superuser:
            return qs
        return qs.filter(company=_company(user))

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user, company=_company(self.request.user))

    @action(detail=True, methods=["post"])
    def publish(self, request, pk=None):
        from django.utils import timezone
        page = self.get_object()
        page.is_published = True
        page.published_at = timezone.now()
        page.save(update_fields=["is_published", "published_at", "updated_at"])
        return Response({"detail": "Page published.", "slug": page.slug, "public_url": page.public_url})

    @action(detail=True, methods=["post"])
    def unpublish(self, request, pk=None):
        page = self.get_object()
        page.is_published = False
        page.save(update_fields=["is_published", "updated_at"])
        return Response({"detail": "Page unpublished."})

    @action(detail=True, methods=["post"])
    def duplicate(self, request, pk=None):
        page     = self.get_object()
        new_page = duplicate_page(page, new_title=request.data.get("title"))
        return Response(LandingPageSerializer(new_page, context={"request": request}).data,
                        status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["get"])
    def stats(self, request, pk=None):
        page = self.get_object()
        from django.db.models import Count
        views_qs = LandingPageView.objects.filter(page=page)
        subs_qs  = LandingPageSubmission.objects.filter(page=page)
        by_utm   = dict(views_qs.values_list("utm_source").annotate(n=Count("id")))
        by_medium= dict(views_qs.values_list("utm_medium").annotate(n=Count("id")))
        return Response({
            "total_views":       page.views_count,
            "total_submissions": page.submissions_count,
            "conversion_rate":   round(page.submissions_count / max(page.views_count, 1) * 100, 1),
            "by_utm_source":     by_utm,
            "by_utm_medium":     by_medium,
        })

    @action(detail=True, methods=["get"])
    def sections(self, request, pk=None):
        page = self.get_object()
        qs   = page.sections.order_by("order")
        return Response(LandingPageSectionSerializer(qs, many=True).data)


class LandingPageSectionViewSet(viewsets.ModelViewSet):
    queryset           = LandingPageSection.objects.all()
    serializer_class   = LandingPageSectionSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        qs   = super().get_queryset()
        user = self.request.user
        if user.is_superuser:
            return qs
        return qs.filter(page__company=_company(user))


class LandingPageSubmissionViewSet(viewsets.ReadOnlyModelViewSet):
    queryset           = LandingPageSubmission.objects.select_related("page", "lead").all()
    serializer_class   = LandingPageSubmissionSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        qs = super().get_queryset()
        if self.request.user.is_superuser:
            return qs
        return qs.filter(page__company=_company(self.request.user))


# ─── Public Page View ─────────────────────────────────────────────────────────

def public_landing_page_view(request, slug):
    """Render and track a public landing page with full UTM capture."""
    page = get_object_or_404(LandingPage, slug=slug, is_published=True)

    # Password check
    if page.password:
        if request.method == "POST" and request.POST.get("page_password") != page.password:
            return render(request, "landing_pages/password.html",
                          {"page": page, "error": "Incorrect password"})
        if request.method == "GET":
            session_key = f"lp_access_{page.pk}"
            if not request.session.get(session_key):
                return render(request, "landing_pages/password.html", {"page": page})

    # Track view
    track_view(page, request)

    utm = extract_utm(request)
    sections = page.sections.filter(is_visible=True).order_by("order")
    submitted = False
    errors    = {}

    # Handle embedded form submission
    if request.method == "POST" and request.POST.get("_form_key"):
        from lead_forms.models import LeadForm
        form_key = request.POST.get("_form_key")
        lead_form = LeadForm.objects.filter(form_key=form_key, is_active=True).first()
        if lead_form:
            data = dict(request.POST)
            data = {k: v[0] if isinstance(v, list) and len(v) == 1 else v for k, v in data.items()}
            data.pop("csrfmiddlewaretoken", None)
            result = submit_from_landing_page(page=page, form=lead_form, data={**data, **utm}, request=request)
            errors = result.get("errors", {})
            if not errors:
                submitted = True
                if page.redirect_after_submit:
                    return redirect(page.redirect_after_submit)

    context = {
        "page":      page,
        "sections":  sections,
        "utm":       utm,
        "submitted": submitted,
        "errors":    errors,
    }
    return render(request, "landing_pages/public_page.html", context)
