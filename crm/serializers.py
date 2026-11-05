from rest_framework import serializers

from crm.models import CallLog, CustomerNote, CustomerProfile, FollowUp, Pipeline, PipelineStage, Deal


class CustomerProfileSerializer(serializers.ModelSerializer):
    class Meta:
        model = CustomerProfile
        fields = ["id", "user", "company", "last_contacted_at", "lifecycle_stage", "metadata"]

    def validate(self, attrs):
        if self.instance and "user" in attrs:
            raise serializers.ValidationError({"user": "The customer user cannot be changed after creation."})
        return attrs


class CustomerNoteSerializer(serializers.ModelSerializer):
    class Meta:
        model = CustomerNote
        fields = ["id", "customer", "author", "note", "created_at"]
        read_only_fields = ["author", "created_at"]


class CallLogSerializer(serializers.ModelSerializer):
    class Meta:
        model = CallLog
        fields = ["id", "customer", "agent", "direction", "duration_seconds", "outcome", "note", "created_at"]
        read_only_fields = ["agent", "created_at"]


class FollowUpSerializer(serializers.ModelSerializer):
    class Meta:
        model = FollowUp
        fields = ["id", "customer", "owner", "title", "due_at", "completed_at", "created_at"]
        read_only_fields = ["owner", "completed_at", "created_at"]


class PipelineSerializer(serializers.ModelSerializer):
    class Meta:
        model = Pipeline
        fields = ["id", "name", "description", "is_default", "is_active", "created_at", "updated_at"]


class PipelineStageSerializer(serializers.ModelSerializer):
    class Meta:
        model = PipelineStage
        fields = ["id", "pipeline", "name", "color", "probability", "sort_order", "is_active", "created_at"]


class DealSerializer(serializers.ModelSerializer):
    class Meta:
        model = Deal
        fields = ["id", "pipeline", "stage", "customer", "title", "description", "value", "currency", "expected_close_date", "is_won", "is_lost", "lost_reason", "metadata", "created_at", "updated_at"]
        read_only_fields = ["created_at", "updated_at"]
