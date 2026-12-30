from rest_framework import serializers

from .models import Lead, LeadActivity, LeadDuplicateRule


class LeadActivitySerializer(serializers.ModelSerializer):
    class Meta:
        model = LeadActivity
        fields = ["id", "lead", "actor", "activity_type", "note", "payload", "created_at"]
        read_only_fields = ["created_at"]


class LeadSerializer(serializers.ModelSerializer):
    """
    Full enterprise Lead serializer — all 23-source fields included.
    """
    # Human-readable display fields (read-only)
    source_display          = serializers.CharField(source="get_source_display",           read_only=True)
    status_display          = serializers.CharField(source="get_status_display",           read_only=True)
    lead_stage_display      = serializers.CharField(source="get_lead_stage_display",       read_only=True)
    conversion_status_display = serializers.CharField(source="get_conversion_status_display", read_only=True)
    priority_display        = serializers.CharField(source="get_priority_display",         read_only=True, default="")

    class Meta:
        model = Lead
        fields = [
            # IDs & relations
            "id",
            "company",
            "created_by",
            "assigned_to",
            "assigned_team",

            # Contact info
            "name",
            "mobile",
            "whatsapp_number",
            "email",
            "company_name",
            "city",
            "state",
            "country",
            "pincode_text",
            "pincode",

            # Campaign & CRM
            "campaign",
            "crm_customer",

            # Classification
            "source",
            "source_display",
            "source_platform",
            "status",
            "status_display",
            "lead_stage",
            "lead_stage_display",
            "conversion_status",
            "conversion_status_display",
            "score",
            "priority",
            "priority_display",

            # Attribution
            "ad_set",
            "ad",
            "keyword",
            "landing_page",
            "utm_source",
            "utm_medium",
            "utm_campaign",
            "utm_term",
            "utm_content",
            "first_touch",
            "last_touch",
            "external_id",
            "interaction_count",

            # Preferences
            "tags",
            "consent",
            "communication_preferences",

            # Meta
            "metadata",
            "next_followup_at",
            "last_contacted_at",
            "is_archived",
            "archived_at",
            "archived_by",
            "crm_sync_status",
            "crm_sync_attempts",
            "crm_sync_last_error",
            "crm_sync_at",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "created_at", "updated_at", "last_contacted_at",
            "interaction_count", "first_touch",
            "is_archived", "archived_at", "archived_by",
            "crm_sync_status", "crm_sync_attempts", "crm_sync_last_error", "crm_sync_at",
            "source_display", "status_display", "lead_stage_display",
            "conversion_status_display", "priority_display",
        ]


class LeadDuplicateRuleSerializer(serializers.ModelSerializer):
    class Meta:
        model = LeadDuplicateRule
        fields = [
            "id", "company", "is_active",
            "check_mobile", "check_email", "check_whatsapp",
            "check_external_id", "check_crm_customer",
            "check_open_lead_only", "dedup_window_days",
            "auto_merge", "notify_on_merge",
            "created_at", "updated_at",
        ]
        read_only_fields = ["created_at", "updated_at"]
