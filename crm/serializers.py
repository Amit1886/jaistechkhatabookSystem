from rest_framework import serializers

from crm.models import CallLog, CRMInteraction, CustomerNote, CustomerProfile, FollowUp, LeadConversion, Pipeline, PipelineStage, Deal


class CustomerProfileSerializer(serializers.ModelSerializer):
    name = serializers.SerializerMethodField()
    email = serializers.SerializerMethodField()
    mobile = serializers.SerializerMethodField()

    class Meta:
        model = CustomerProfile
        fields = ["id", "user", "company", "last_contacted_at", "lifecycle_stage", "metadata", "name", "email", "mobile"]

    def get_name(self, obj):
        u = obj.user
        return u.get_full_name() or u.username

    def get_email(self, obj):
        return getattr(obj.user, "email", "") or ""

    def get_mobile(self, obj):
        return getattr(obj.user, "mobile", "") or ""

    def validate(self, attrs):
        if self.instance and "user" in attrs:
            raise serializers.ValidationError({"user": "The customer user cannot be changed after creation."})
        return attrs


class CustomerNoteSerializer(serializers.ModelSerializer):
    author_name = serializers.SerializerMethodField()

    class Meta:
        model = CustomerNote
        fields = ["id", "customer", "author", "author_name", "note", "created_at"]
        read_only_fields = ["author", "created_at"]

    def get_author_name(self, obj):
        if obj.author:
            return obj.author.get_full_name() or obj.author.username
        return "System"


class CallLogSerializer(serializers.ModelSerializer):
    agent_name = serializers.SerializerMethodField()

    class Meta:
        model = CallLog
        fields = ["id", "customer", "agent", "agent_name", "direction", "duration_seconds", "outcome", "note", "created_at"]
        read_only_fields = ["agent", "created_at"]

    def get_agent_name(self, obj):
        if obj.agent:
            return obj.agent.get_full_name() or obj.agent.username
        return ""


class FollowUpSerializer(serializers.ModelSerializer):
    owner_name = serializers.SerializerMethodField()

    class Meta:
        model = FollowUp
        fields = ["id", "customer", "owner", "owner_name", "title", "due_at", "completed_at", "created_at"]
        read_only_fields = ["owner", "completed_at", "created_at"]

    def get_owner_name(self, obj):
        if obj.owner:
            return obj.owner.get_full_name() or obj.owner.username
        return "Unassigned"


class PipelineSerializer(serializers.ModelSerializer):
    class Meta:
        model = Pipeline
        fields = ["id", "name", "description", "is_default", "is_active", "created_at", "updated_at"]


class PipelineStageSerializer(serializers.ModelSerializer):
    pipeline_name = serializers.SerializerMethodField()

    class Meta:
        model = PipelineStage
        fields = ["id", "pipeline", "pipeline_name", "name", "color", "probability", "sort_order", "is_active", "created_at"]

    def get_pipeline_name(self, obj):
        return obj.pipeline.name if obj.pipeline_id else ""


class DealSerializer(serializers.ModelSerializer):
    customer_name = serializers.SerializerMethodField()
    pipeline_name = serializers.SerializerMethodField()
    stage_name = serializers.SerializerMethodField()
    stage_color = serializers.SerializerMethodField()

    class Meta:
        model = Deal
        fields = [
            "id", "pipeline", "pipeline_name", "stage", "stage_name", "stage_color",
            "customer", "customer_name", "title", "description", "value", "currency",
            "expected_close_date", "is_won", "is_lost", "lost_reason", "metadata",
            "created_at", "updated_at",
        ]
        read_only_fields = ["created_at", "updated_at"]

    def get_customer_name(self, obj):
        if obj.customer_id and obj.customer:
            u = obj.customer.user
            return u.get_full_name() or u.username
        return ""

    def get_pipeline_name(self, obj):
        return obj.pipeline.name if obj.pipeline_id else ""

    def get_stage_name(self, obj):
        return obj.stage.name if obj.stage_id else ""

    def get_stage_color(self, obj):
        return obj.stage.color if obj.stage_id else "#8b5cf6"


class CRMInteractionSerializer(serializers.ModelSerializer):
    owner_name = serializers.SerializerMethodField()
    channel_display = serializers.SerializerMethodField()

    class Meta:
        model = CRMInteraction
        fields = [
            "id", "customer", "lead", "owner", "owner_name",
            "channel", "channel_display", "subject", "body",
            "scheduled_at", "completed_at", "status", "metadata", "created_at",
        ]
        read_only_fields = ["owner", "created_at"]

    def get_owner_name(self, obj):
        if obj.owner:
            return obj.owner.get_full_name() or obj.owner.username
        return "System"

    def get_channel_display(self, obj):
        return obj.get_channel_display()


class LeadConversionSerializer(serializers.ModelSerializer):
    class Meta:
        model = LeadConversion
        fields = ["id", "lead", "customer", "deal", "campaign", "converted_at", "revenue", "roi_data"]
