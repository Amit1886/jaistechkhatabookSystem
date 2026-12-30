"""
marketing/views.py — Phase 4+5 Enterprise Marketing Command Center
===================================================================
API ViewSets:
  CampaignViewSet         — full CRUD + pause/resume/duplicate/metrics/stats actions
  CampaignMetricsViewSet  — read-only metrics
  AdSetViewSet            — full CRUD
  AdCreativeViewSet       — full CRUD
  IntegrationConnectionViewSet

Django HTML Views:
  MarketingCommandCenterView  — enterprise 18-metric dashboard
  CampaignBuilderView         — 7-step multi-platform campaign builder
  LeadFormsView               — lead form management
  IntegrationHubView          — platform connection management
  PublicLeadFormView          — public form submission (no auth)
"""

import copy
import logging
from decimal import Decimal

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.db import models as djm
from django.db.models import Count, Sum, Avg, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.text import slugify
from django.views import View
from rest_framework import permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from uuid import uuid4

from leads.services import ingest_lead

from .models import (
    AdCreative,
    AdSet,
    AdVariant,
    Campaign,
    CampaignMessage,
    CampaignMetrics,
    IntegrationConnection,
    LeadForm,
)
from .serializers import (
    AdCreativeSerializer,
    AdSetSerializer,
    AdVariantSerializer,
    CampaignMessageSerializer,
    CampaignMetricsSerializer,
    CampaignSerializer,
    IntegrationConnectionSerializer,
    LeadFormSerializer,
)
from .services import generate_ad_copy, start_campaign

logger = logging.getLogger(__name__)


def _company(user):
    return getattr(getattr(user, "userprofile", None), "company", None)


class MarketingPermission(permissions.BasePermission):
    action_keys = {
        "list": "campaign.view", "retrieve": "campaign.view", "create": "campaign.create",
        "update": "campaign.edit", "partial_update": "campaign.edit", "destroy": "campaign.edit",
        "start": "campaign.manage", "pause": "campaign.manage", "resume": "campaign.manage",
        "duplicate": "campaign.create", "generate_copy": "campaign.manage",
        "command_center": "campaign.view", "metrics": "campaign.metrics.view",
    }

    def has_permission(self, request, view):
        user = request.user
        if not user or not user.is_authenticated:
            return False
        if user.is_superuser or user.is_staff:
            return True
        key = self.action_keys.get(getattr(view, "action", "list"), "campaign.view")
        try:
            if not user.has_permission(key):
                return False
            from enterprise_control.abac_service import get_effective_abac_decision
            return get_effective_abac_decision("allow", user, key).final_decision == "allow"
        except Exception:
            return False


# ══════════════════════════════════════════════════════════════════════════════
#  API ViewSets
# ══════════════════════════════════════════════════════════════════════════════

class CampaignViewSet(viewsets.ModelViewSet):
    """Full enterprise campaign management API."""
    queryset           = Campaign.objects.prefetch_related("metrics", "ad_sets").all()
    serializer_class   = CampaignSerializer
    permission_classes = [MarketingPermission]

    def get_queryset(self):
        qs   = super().get_queryset()
        user = self.request.user
        if user.is_superuser:
            return qs
        company = _company(user)
        return qs.filter(Q(company=company) | Q(company__isnull=True))

    def perform_create(self, serializer):
        serializer.save(company=_company(self.request.user), created_by=self.request.user)

    # ── POST /campaigns/{id}/start/ ───────────────────────────────────────────
    @action(detail=True, methods=["post"])
    def start(self, request, pk=None):
        campaign = self.get_object()
        start_campaign(campaign=campaign, actor=request.user)
        return Response(CampaignSerializer(campaign, context={"request": request}).data)

    # ── POST /campaigns/{id}/pause/ ───────────────────────────────────────────
    @action(detail=True, methods=["post"])
    def pause(self, request, pk=None):
        campaign = self.get_object()
        if campaign.status != Campaign.Status.RUNNING:
            return Response({"detail": "Only running campaigns can be paused."}, status=400)
        campaign.mark_paused()
        return Response(CampaignSerializer(campaign, context={"request": request}).data)

    # ── POST /campaigns/{id}/resume/ ──────────────────────────────────────────
    @action(detail=True, methods=["post"])
    def resume(self, request, pk=None):
        campaign = self.get_object()
        if campaign.status != Campaign.Status.PAUSED:
            return Response({"detail": "Only paused campaigns can be resumed."}, status=400)
        campaign.mark_running()
        return Response(CampaignSerializer(campaign, context={"request": request}).data)

    # ── POST /campaigns/{id}/duplicate/ ───────────────────────────────────────
    @action(detail=True, methods=["post"])
    def duplicate(self, request, pk=None):
        original = self.get_object()
        clone = copy.copy(original)
        clone.pk           = None
        clone.id           = None
        clone.status       = Campaign.Status.DRAFT
        clone.name         = f"{original.name} (Copy)"
        clone.budget_spent = Decimal("0")
        clone.recipients_total  = 0
        clone.recipients_sent   = 0
        clone.recipients_failed = 0
        clone.started_at   = None
        clone.completed_at = None
        clone.last_error   = ""
        clone.created_by   = request.user
        clone.save()
        return Response(
            CampaignSerializer(clone, context={"request": request}).data,
            status=status.HTTP_201_CREATED,
        )

    # ── GET /campaigns/{id}/metrics/ ──────────────────────────────────────────
    @action(detail=True, methods=["get"])
    def metrics(self, request, pk=None):
        campaign = self.get_object()
        qs       = campaign.metrics.order_by("date")
        return Response(CampaignMetricsSerializer(qs, many=True).data)

    # ── GET /campaigns/command_center/ ────────────────────────────────────────
    @action(detail=False, methods=["get"])
    def command_center(self, request):
        """
        Aggregated dashboard stats across all campaigns for the company.
        Returns: total spend, impressions, reach, clicks, leads,
                 customers, revenue, ROAS, and per-platform breakdown.
        """
        qs       = self.get_queryset()
        m_qs     = CampaignMetrics.objects.filter(campaign__in=qs)
        totals   = m_qs.aggregate(
            spend        = Sum("spend"),
            impressions  = Sum("impressions"),
            reach        = Sum("reach"),
            clicks       = Sum("clicks"),
            leads        = Sum("leads"),
            qualified    = Sum("qualified_leads"),
            opportunities= Sum("opportunities"),
            customers    = Sum("customers"),
            revenue      = Sum("revenue"),
        )
        spend   = totals["spend"]   or Decimal("0")
        revenue = totals["revenue"] or Decimal("0")
        clicks  = totals["clicks"]  or 0
        impressions = totals["impressions"] or 0

        by_channel = list(
            qs.values("channel")
            .annotate(count=Count("id"), total_spend=Sum("budget_spent"))
            .order_by("-count")
        )
        by_status  = list(
            qs.values("status").annotate(count=Count("id")).order_by()
        )
        return Response({
            "totals": {
                **totals,
                "roas":             round(float(revenue / spend), 2) if spend else 0,
                "ctr":              round(clicks / impressions * 100, 2) if impressions else 0,
                "cpl":              round(float(spend / totals["leads"]), 2) if totals["leads"] else 0,
                "conversion_rate":  round(totals["customers"] / totals["leads"] * 100, 2) if totals["leads"] else 0,
            },
            "by_channel": by_channel,
            "by_status":  by_status,
            "campaigns_count": {
                "total":     qs.count(),
                "running":   qs.filter(status=Campaign.Status.RUNNING).count(),
                "paused":    qs.filter(status=Campaign.Status.PAUSED).count(),
                "draft":     qs.filter(status=Campaign.Status.DRAFT).count(),
                "completed": qs.filter(status=Campaign.Status.COMPLETED).count(),
            },
        })

    # ── POST /campaigns/generate_copy/ ────────────────────────────────────────
    @action(detail=False, methods=["post"])
    def generate_copy(self, request):
        objective = request.data.get("objective") or "promote"
        product   = request.data.get("product")   or "your product"
        language  = request.data.get("language")  or "en"
        return Response({"copy": generate_ad_copy(objective=objective, product=product, language=language)})


class CampaignMetricsViewSet(viewsets.ReadOnlyModelViewSet):
    queryset           = CampaignMetrics.objects.select_related("campaign").all()
    serializer_class   = CampaignMetricsSerializer
    permission_classes = [MarketingPermission]

    def get_queryset(self):
        qs = super().get_queryset()
        if self.request.user.is_superuser:
            return qs
        company = _company(self.request.user)
        return qs.filter(campaign__company=company)


class AdSetViewSet(viewsets.ModelViewSet):
    queryset           = AdSet.objects.select_related("campaign").prefetch_related("creatives").all()
    serializer_class   = AdSetSerializer
    permission_classes = [MarketingPermission]

    def get_queryset(self):
        qs = super().get_queryset()
        if self.request.user.is_superuser:
            return qs
        company = _company(self.request.user)
        return qs.filter(campaign__company=company)


class AdCreativeViewSet(viewsets.ModelViewSet):
    queryset           = AdCreative.objects.select_related("ad_set__campaign", "creative_asset", "lead_form").all()
    serializer_class   = AdCreativeSerializer
    permission_classes = [MarketingPermission]

    def get_queryset(self):
        qs = super().get_queryset()
        if self.request.user.is_superuser:
            return qs
        company = _company(self.request.user)
        return qs.filter(ad_set__campaign__company=company)


class CampaignMessageViewSet(viewsets.ReadOnlyModelViewSet):
    queryset           = CampaignMessage.objects.select_related("campaign", "lead", "user").all()
    serializer_class   = CampaignMessageSerializer
    permission_classes = [MarketingPermission]

    def get_queryset(self):
        qs = super().get_queryset()
        if self.request.user.is_superuser:
            return qs
        company = _company(self.request.user)
        return qs.filter(Q(campaign__company=company) | Q(campaign__company__isnull=True))


class IntegrationConnectionViewSet(viewsets.ModelViewSet):
    queryset           = IntegrationConnection.objects.all()
    serializer_class   = IntegrationConnectionSerializer
    permission_classes = [MarketingPermission]

    def get_queryset(self):
        qs = super().get_queryset()
        if self.request.user.is_superuser:
            return qs
        return qs.filter(company=_company(self.request.user))

    def perform_create(self, serializer):
        serializer.save(company=_company(self.request.user))


# ══════════════════════════════════════════════════════════════════════════════
#  HTML Views
# ══════════════════════════════════════════════════════════════════════════════

class MarketingCommandCenterView(LoginRequiredMixin, View):
    def get(self, request):
        company   = _company(request.user)
        campaigns = (
            Campaign.objects
            .filter(company=company)
            .prefetch_related("metrics")
            .order_by("-created_at")
        )

        # Aggregate totals from metrics
        m_qs    = CampaignMetrics.objects.filter(campaign__company=company)
        totals  = m_qs.aggregate(
            spend       = Sum("spend"),
            impressions = Sum("impressions"),
            reach       = Sum("reach"),
            clicks      = Sum("clicks"),
            leads       = Sum("leads"),
            customers   = Sum("customers"),
            revenue     = Sum("revenue"),
        )
        spend   = totals.get("spend")   or Decimal("0")
        revenue = totals.get("revenue") or Decimal("0")
        clicks  = totals.get("clicks")  or 0
        imprs   = totals.get("impressions") or 0
        leads   = totals.get("leads")   or 0
        customers = totals.get("customers") or 0

        # Per-platform breakdown
        by_channel = list(
            campaigns.values("channel")
            .annotate(count=Count("id"), spent=Sum("budget_spent"))
            .order_by("-count")
        )
        integrations = IntegrationConnection.objects.filter(company=company)
        lead_forms   = LeadForm.objects.filter(company=company, is_active=True)[:6]

        context = {
            "campaigns": campaigns[:50],
            "integrations": integrations,
            "lead_forms": lead_forms,
            "by_channel": by_channel,
            # KPI bar
            "total_spend":       spend,
            "total_impressions": imprs,
            "total_reach":       totals.get("reach") or 0,
            "total_clicks":      clicks,
            "total_leads":       leads,
            "total_customers":   customers,
            "total_revenue":     revenue,
            "roas":              round(float(revenue / spend), 2) if spend else 0,
            "ctr":               round(clicks / imprs * 100, 2) if imprs else 0,
            "cpl":               round(float(spend / leads), 2) if leads else 0,
            "conversion_rate":   round(customers / leads * 100, 1) if leads else 0,
            # counts
            "running_count":     campaigns.filter(status=Campaign.Status.RUNNING).count(),
            "paused_count":      campaigns.filter(status=Campaign.Status.PAUSED).count(),
            "draft_count":       campaigns.filter(status=Campaign.Status.DRAFT).count(),
            "channels":          Campaign.Channel.choices,
            "statuses":          Campaign.Status.choices,
        }
        return render(request, "marketing/command_center.html", context)


class CampaignBuilderView(LoginRequiredMixin, View):
    def get(self, request):
        company = _company(request.user)
        return render(request, "marketing/campaign_builder.html", {
            "hide_sidebar": True,
            "channels":   Campaign.Channel.choices,
            "objectives": Campaign.Objective.choices,
            "statuses":   Campaign.Status.choices,
            "campaigns":  Campaign.objects.filter(company=company).order_by("-created_at")[:20],
            "lead_forms": LeadForm.objects.filter(company=company, is_active=True),
        })

    def post(self, request):
        company = _company(request.user)
        if company is None:
            messages.error(request, "Select a company before creating a campaign.")
            return redirect("marketing:command_center")

        name      = (request.POST.get("name") or "").strip()
        channel   = request.POST.get("channel")
        objective = request.POST.get("objective") or Campaign.Objective.LEAD_GENERATION

        if not name or channel not in dict(Campaign.Channel.choices):
            messages.error(request, "Campaign name and a valid platform are required.")
            return redirect("marketing:campaign_builder")

        publish_action = request.POST.get("publish", "draft")
        status_map = {
            "draft": Campaign.Status.DRAFT,
            "schedule": Campaign.Status.SCHEDULED,
            "launch": Campaign.Status.RUNNING
        }
        campaign_status = status_map.get(publish_action, Campaign.Status.DRAFT)

        campaign = Campaign.objects.create(
            company    = company,
            created_by = request.user,
            name       = name,
            channel    = channel,
            status     = campaign_status,
            objective  = objective,
            ad_copy    = (request.POST.get("primary_text") or "").strip(),
            budget_daily  = request.POST.get("budget_daily")  or 0,
            budget_total  = request.POST.get("budget_total")  or 0,
            scheduled_at  = request.POST.get("scheduled_at")  or None,
            audience   = {
                "location":  request.POST.get("location", ""),
                "age_min":   request.POST.get("age_min", "18"),
                "age_max":   request.POST.get("age_max", "65"),
                "gender":    request.POST.get("gender", "all"),
                "interests": request.POST.get("interests", ""),
            },
            metadata   = {
                "headline":     request.POST.get("headline", ""),
                "cta":          request.POST.get("cta", "learn_more"),
                "landing_page": request.POST.get("landing_page", ""),
                "utm_source":   request.POST.get("utm_source", ""),
                "utm_medium":   request.POST.get("utm_medium", ""),
                "utm_campaign": request.POST.get("utm_campaign", ""),
            },
        )
        
        if campaign.status == Campaign.Status.RUNNING:
            messages.success(request, f"🚀 Campaign '{campaign.name}' launched successfully.")
        elif campaign.status == Campaign.Status.SCHEDULED:
            messages.success(request, f"📅 Campaign '{campaign.name}' scheduled successfully.")
        else:
            messages.success(request, f"✅ Campaign '{campaign.name}' saved as Draft.")
            
        return redirect("marketing:command_center")


class LeadFormsView(LoginRequiredMixin, View):
    def get(self, request):
        company = _company(request.user)
        return render(request, "marketing/lead_forms.html", {
            "forms":     LeadForm.objects.filter(company=company).select_related("campaign"),
            "campaigns": Campaign.objects.filter(company=company).order_by("name"),
        })

    def post(self, request):
        company = _company(request.user)
        name    = (request.POST.get("name") or "").strip()
        if company is None or not name:
            messages.error(request, "A company and form name are required.")
            return redirect("marketing:lead_forms")
        slug = slugify(request.POST.get("slug") or name)[:60] or "lead-form"
        if LeadForm.objects.filter(slug=slug).exists():
            slug = f"{slug}-{uuid4().hex[:7]}"
        LeadForm.objects.create(
            company     = company,
            campaign_id = request.POST.get("campaign") or None,
            name        = name,
            slug        = slug,
            description = (request.POST.get("description") or "").strip(),
            fields      = [
                {"name": "name",        "label": "Full name",          "required": True},
                {"name": "mobile",      "label": "Mobile number",      "required": True},
                {"name": "email",       "label": "Email",              "type": "email", "required": False},
                {"name": "requirement", "label": "How can we help?",   "type": "textarea", "required": False},
            ],
        )
        messages.success(request, "Lead form created.")
        return redirect("marketing:lead_forms")


class IntegrationHubView(LoginRequiredMixin, View):
    def get(self, request):
        company  = _company(request.user)
        existing = {item.platform: item for item in IntegrationConnection.objects.filter(company=company)}
        platforms = [
            {"key": key, "label": label, "connection": existing.get(key)}
            for key, label in IntegrationConnection.Platform.choices
        ]
        return render(request, "marketing/integrations.html", {"platforms": platforms})

    def post(self, request):
        company  = _company(request.user)
        platform = request.POST.get("platform")
        if company is None or platform not in dict(IntegrationConnection.Platform.choices):
            messages.error(request, "Invalid integration request.")
        else:
            ref = (request.POST.get("credential_reference") or "").strip()
            IntegrationConnection.objects.update_or_create(
                company  = company,
                platform = platform,
                defaults = {
                    "credential_reference": ref,
                    "status": "configured" if ref else "disconnected",
                },
            )
            messages.success(request, "Integration saved. Store the actual secret only in your environment or secret manager.")
        return redirect("marketing:integrations")


class PublicLeadFormView(View):
    def get(self, request, slug):
        lead_form = get_object_or_404(
            LeadForm.objects.select_related("campaign", "company"),
            slug=slug, is_active=True,
        )
        return render(request, "marketing/public_lead_form.html", {"lead_form": lead_form})

    def post(self, request, slug):
        from django.db.models import F
        lead_form = get_object_or_404(
            LeadForm.objects.select_related("campaign", "company"),
            slug=slug, is_active=True,
        )
        payload = {
            key: request.POST.get(key, "")
            for key in (
                "name", "mobile", "email", "company_name",
                "city", "state", "country",
                "utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content",
            )
        }
        payload.update({
            "source":         "website",
            "source_platform": "lead_form",
            "campaign_id":    lead_form.campaign_id,
            "landing_page":   request.build_absolute_uri(),
            "consent":        request.POST.get("consent") == "on",
            "custom_fields":  {
                field.get("name"): request.POST.get(field.get("name"), "")
                for field in lead_form.fields
                if field.get("name") not in payload
            },
        })
        lead, created = ingest_lead(company=lead_form.company, payload=payload, source="website")
        LeadForm.objects.filter(pk=lead_form.pk).update(
            submissions_count=F("submissions_count") + (1 if created else 0)
        )
        if lead_form.redirect_url:
            return redirect(lead_form.redirect_url)
        return render(request, "marketing/public_lead_form.html", {
            "lead_form": lead_form,
            "submitted": True,
        })


# ─── Phase 6 — AdVariantViewSet ──────────────────────────────────────────────────────

class AdVariantViewSet(viewsets.ModelViewSet):
    """
    AI Ad Creative Variants.
    POST /api/marketing/ad-variants/{campaign_id}/generate/  ← generate new variants
    POST /api/marketing/ad-variants/{id}/approve/            ← approve variant (admin only)
    POST /api/marketing/ad-variants/{id}/reject/             ← reject variant
    GET  /api/marketing/ad-variants/?campaign={id}           ← list variants for campaign
    """
    queryset         = AdVariant.objects.select_related("campaign", "created_by", "approved_by").all()
    serializer_class = AdVariantSerializer
    permission_classes = [MarketingPermission]

    def get_queryset(self):
        qs = super().get_queryset()
        user = self.request.user
        if not user.is_superuser:
            company = _company(user)
            qs = qs.filter(campaign__company=company)
        campaign_id = self.request.query_params.get("campaign")
        if campaign_id:
            qs = qs.filter(campaign_id=campaign_id)
        variant_type = self.request.query_params.get("variant_type")
        if variant_type:
            qs = qs.filter(variant_type=variant_type)
        approved = self.request.query_params.get("approved")
        if approved is not None:
            qs = qs.filter(approved=(approved.lower() == "true"))
        return qs

    # ── POST /api/marketing/ad-variants/generate/ ──────────────────────────────

    @action(detail=False, methods=["post"], url_path="generate")
    def generate(self, request):
        """
        Generate AI ad creative variants for a campaign.
        Body: { campaign_id, variant_type, count (5/10/20), optimization_goal }
        SAFETY: All variants start unapproved. No money spent. No auto-publish.
        """
        from marketing.ai_creative import generate_ad_variants

        campaign_id = request.data.get("campaign_id")
        if not campaign_id:
            return Response({"detail": "campaign_id is required"}, status=status.HTTP_400_BAD_REQUEST)

        campaign = Campaign.objects.filter(pk=campaign_id).first()
        if not campaign:
            return Response({"detail": "Campaign not found"}, status=status.HTTP_404_NOT_FOUND)

        # Scope check
        if not request.user.is_superuser and campaign.company != _company(request.user):
            return Response({"detail": "Not found"}, status=status.HTTP_404_NOT_FOUND)

        variant_type = request.data.get("variant_type", AdVariant.VariantType.AD_COPY)
        valid_types  = [c[0] for c in AdVariant.VariantType.choices]
        if variant_type not in valid_types:
            return Response(
                {"detail": f"Invalid variant_type. Choose: {valid_types}"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        count = int(request.data.get("count", 5))
        optimization_goal = request.data.get("optimization_goal", AdVariant.OptimizationGoal.CTR)

        try:
            variants = generate_ad_variants(
                campaign=campaign,
                variant_type=variant_type,
                count=count,
                optimization_goal=optimization_goal,
                actor=request.user,
            )
        except Exception as exc:
            logger.exception("AdVariant generation error: %s", exc)
            return Response({"detail": str(exc)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

        return Response(
            {
                "generated": len(variants),
                "approved":  False,   # SAFETY reminder
                "message":   "Variants generated. Review and approve before use in published ads.",
                "variants":  AdVariantSerializer(variants, many=True, context={"request": request}).data,
            },
            status=status.HTTP_201_CREATED,
        )

    # ── POST /api/marketing/ad-variants/{id}/approve/ ───────────────────────

    @action(detail=True, methods=["post"])
    def approve(self, request, pk=None):
        """Approve a variant for use. Requires is_staff or campaign manager role."""
        variant = self.get_object()
        if not (request.user.is_staff or request.user.is_superuser):
            return Response({"detail": "Only staff/admin can approve creatives."}, status=status.HTTP_403_FORBIDDEN)
        variant.approve(approver=request.user)
        return Response(
            {
                "detail": "Variant approved.",
                "variant": AdVariantSerializer(variant, context={"request": request}).data,
            }
        )

    # ── POST /api/marketing/ad-variants/{id}/reject/ ───────────────────────

    @action(detail=True, methods=["post"])
    def reject(self, request, pk=None):
        """Reject a variant with optional reason."""
        variant = self.get_object()
        reason = str(request.data.get("reason") or "")
        variant.reject(reason=reason)
        return Response({"detail": "Variant rejected.", "reason": reason})