from rest_framework import serializers

from .models import (
    AdCreative,
    AdSet,
    AdVariant,
    Campaign,
    CampaignMessage,
    CampaignMetrics,
    CreativeAsset,
    IntegrationConnection,
    LeadForm,
    QRCode,
)


# ─── Campaign ─────────────────────────────────────────────────────────────────

class CampaignSerializer(serializers.ModelSerializer):
    channel_display   = serializers.CharField(source="get_channel_display",   read_only=True)
    status_display    = serializers.CharField(source="get_status_display",    read_only=True)
    objective_display = serializers.CharField(source="get_objective_display", read_only=True)

    # Aggregated metrics (read-only convenience fields)
    total_spend       = serializers.SerializerMethodField()
    total_leads       = serializers.SerializerMethodField()
    total_impressions = serializers.SerializerMethodField()
    total_clicks      = serializers.SerializerMethodField()
    avg_roas          = serializers.SerializerMethodField()

    class Meta:
        model  = Campaign
        fields = [
            "id", "company", "created_by",
            "name", "channel", "channel_display",
            "status", "status_display",
            "objective", "objective_display",
            "audience", "pincodes", "language",
            "budget_daily", "budget_total", "budget_spent", "optimize_goal",
            "ai_prompt", "ad_copy", "ai_creative_url",
            "scheduled_at", "started_at", "completed_at", "last_error",
            "recipients_total", "recipients_sent", "recipients_failed",
            "metadata",
            # aggregated
            "total_spend", "total_leads", "total_impressions", "total_clicks", "avg_roas",
            "created_at", "updated_at",
        ]
        read_only_fields = [
            "created_at", "updated_at", "started_at", "completed_at", "last_error",
            "recipients_total", "recipients_sent", "recipients_failed",
            "channel_display", "status_display", "objective_display",
            "total_spend", "total_leads", "total_impressions", "total_clicks", "avg_roas",
        ]

    def _metrics(self, obj):
        return getattr(obj, "_prefetched_metrics", None) or obj.metrics.all()

    def get_total_spend(self, obj):
        return str(sum(m.spend for m in self._metrics(obj)))

    def get_total_leads(self, obj):
        return sum(m.leads for m in self._metrics(obj))

    def get_total_impressions(self, obj):
        return sum(m.impressions for m in self._metrics(obj))

    def get_total_clicks(self, obj):
        return sum(m.clicks for m in self._metrics(obj))

    def get_avg_roas(self, obj):
        rows = [m.roas for m in self._metrics(obj) if m.roas]
        return str(round(sum(rows) / len(rows), 2)) if rows else "0"


# ─── CampaignMetrics ──────────────────────────────────────────────────────────

class CampaignMetricsSerializer(serializers.ModelSerializer):
    class Meta:
        model  = CampaignMetrics
        fields = [
            "id", "campaign", "date", "platform_account",
            "impressions", "reach", "clicks", "video_views", "engagement",
            "spend", "leads", "qualified_leads", "opportunities", "customers", "revenue",
            "ctr", "cpc", "cpl", "cpa", "roas", "conversion_rate",
            "synced_at",
        ]
        read_only_fields = ["synced_at"]


# ─── AdSet ────────────────────────────────────────────────────────────────────

class AdSetSerializer(serializers.ModelSerializer):
    status_display            = serializers.CharField(source="get_status_display",            read_only=True)
    optimization_goal_display = serializers.CharField(source="get_optimization_goal_display", read_only=True)

    class Meta:
        model  = AdSet
        fields = [
            "id", "campaign",
            "name", "status", "status_display",
            "location", "age_min", "age_max", "gender",
            "interests", "custom_audiences", "devices", "languages", "placement",
            "budget_daily", "budget_total", "start_date", "end_date",
            "optimization_goal", "optimization_goal_display",
            "bid_strategy", "bid_amount",
            "external_id", "metadata",
            "created_at", "updated_at",
        ]
        read_only_fields = ["created_at", "updated_at", "status_display", "optimization_goal_display"]


# ─── AdCreative ───────────────────────────────────────────────────────────────

class AdCreativeSerializer(serializers.ModelSerializer):
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    cta_display    = serializers.CharField(source="get_cta_display",    read_only=True)
    tracking_url   = serializers.CharField(source="full_tracking_url",  read_only=True)

    class Meta:
        model  = AdCreative
        fields = [
            "id", "ad_set", "creative_asset", "lead_form",
            "name", "headline", "primary_text", "description",
            "cta", "cta_display",
            "landing_page", "display_url",
            "utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content",
            "tracking_params", "tracking_url",
            "status", "status_display",
            "preview_url", "external_id", "rejection_reason",
            "metadata",
            "created_at", "updated_at",
        ]
        read_only_fields = [
            "created_at", "updated_at",
            "status_display", "cta_display", "tracking_url",
        ]


# ─── CampaignMessage ──────────────────────────────────────────────────────────

class CampaignMessageSerializer(serializers.ModelSerializer):
    class Meta:
        model  = CampaignMessage
        fields = ["id", "campaign", "lead", "user", "destination", "payload", "status", "provider_ref", "last_error", "created_at", "sent_at"]
        read_only_fields = ["created_at", "sent_at"]


# ─── LeadForm ─────────────────────────────────────────────────────────────────

class LeadFormSerializer(serializers.ModelSerializer):
    class Meta:
        model  = LeadForm
        fields = ["id", "company", "campaign", "name", "slug", "description", "fields", "thank_you_message", "redirect_url", "is_active", "submissions_count", "created_at", "updated_at"]
        read_only_fields = ["created_at", "updated_at", "submissions_count"]


# ─── IntegrationConnection ────────────────────────────────────────────────────

class IntegrationConnectionSerializer(serializers.ModelSerializer):
    platform_display = serializers.CharField(source="get_platform_display", read_only=True)

    class Meta:
        model  = IntegrationConnection
        fields = ["id", "company", "platform", "platform_display", "status", "credential_reference", "last_synced_at", "last_error", "metadata", "created_at", "updated_at"]
        read_only_fields = ["created_at", "updated_at", "last_synced_at", "last_error", "platform_display"]


# ─── QRCode ───────────────────────────────────────────────────────────────────

class QRCodeSerializer(serializers.ModelSerializer):
    class Meta:
        model  = QRCode
        fields = ["id", "agent", "campaign", "kind", "target_url", "scan_count", "last_scanned_at", "metadata", "created_at", "updated_at"]
        read_only_fields = ["created_at", "updated_at", "scan_count", "last_scanned_at"]


# ─── Phase 6 — AdVariant ──────────────────────────────────────────────────────

class AdVariantSerializer(serializers.ModelSerializer):
    variant_type_display    = serializers.CharField(source="get_variant_type_display",        read_only=True)
    optimization_goal_display = serializers.CharField(source="get_optimization_goal_display", read_only=True)
    approved_by_name        = serializers.SerializerMethodField()

    class Meta:
        model  = AdVariant
        fields = [
            "id", "campaign", "created_by",
            "variant_type", "variant_type_display",
            "platform",
            "optimization_goal", "optimization_goal_display",
            "content", "variant_index",
            "predicted_ctr", "predicted_cpl", "ai_score",
            "approved", "approved_by", "approved_by_name", "approved_at", "rejection_reason",
            "generation_metadata",
            "created_at", "updated_at",
        ]
        read_only_fields = [
            "created_by", "ai_score", "predicted_ctr", "predicted_cpl",
            "approved_by", "approved_by_name", "approved_at",
            "variant_type_display", "optimization_goal_display",
            "generation_metadata", "created_at", "updated_at",
        ]

    def get_approved_by_name(self, obj):
        if obj.approved_by:
            return str(obj.approved_by)
        return None
