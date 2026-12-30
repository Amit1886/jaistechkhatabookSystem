"""
whatsapp.hub.serializers
=========================
DRF serializers for the Hub Management API.

SECURITY RULES:
  - Credentials (access_token, app_secret, gateway_api_key, webhook_secret)
    are NEVER included in any serializer output field.
  - Read-only fields derived from encrypted model columns are sanitised.
  - All write operations go through service functions, not direct model saves.
"""
from __future__ import annotations

from rest_framework import serializers

from whatsapp.models import ProviderSwitchLog, WhatsAppAccount


# ---------------------------------------------------------------------------
# Provider account (configuration) — read-only serializer (safe for API responses)
# ---------------------------------------------------------------------------

class WhatsAppAccountHubSerializer(serializers.ModelSerializer):
    """
    Safe, read-only view of a WhatsAppAccount for hub management.
    Credentials are NEVER returned.
    """
    provider_display        = serializers.CharField(source="get_provider_display", read_only=True)
    status_display          = serializers.CharField(source="get_status_display",   read_only=True)
    configuration_valid     = serializers.SerializerMethodField()
    capabilities            = serializers.SerializerMethodField()
    connection_status_label = serializers.SerializerMethodField()

    class Meta:
        model  = WhatsAppAccount
        fields = [
            "id",
            "label",
            "provider",
            "provider_display",
            "phone_number",
            "status",
            "status_display",
            "is_active",
            "is_active_provider",
            "last_seen_at",
            "last_health_check_at",
            "health_check_detail",
            "configuration_valid",
            "capabilities",
            "connection_status_label",
            "created_at",
            "updated_at",
            # Explicitly excluded (never returned):
            # meta_access_token, meta_app_secret, gateway_api_key,
            # webhook_secret, meta_verify_token, meta_phone_number_id (show only),
            # gateway_base_url, gateway_session_id
        ]
        read_only_fields = fields

    def get_configuration_valid(self, obj: WhatsAppAccount) -> bool:
        try:
            from whatsapp.hub.switch_service import get_hub_adapter_for_account
            adapter = get_hub_adapter_for_account(obj)
            return adapter.validate_configuration().ok
        except Exception:
            return False

    def get_capabilities(self, obj: WhatsAppAccount) -> list[str]:
        try:
            from whatsapp.hub.switch_service import get_hub_adapter_for_account
            adapter = get_hub_adapter_for_account(obj)
            return sorted(c.value for c in adapter.capabilities)
        except Exception:
            return []

    def get_connection_status_label(self, obj: WhatsAppAccount) -> str:
        # Fast path — derive from stored status without a network call
        return obj.status


# ---------------------------------------------------------------------------
# Provider registry entry (registered providers list)
# ---------------------------------------------------------------------------

class RegisteredProviderSerializer(serializers.Serializer):
    """Read-only representation of a registered provider from the hub registry."""
    provider_key    = serializers.CharField()
    display_name    = serializers.CharField()
    capabilities    = serializers.ListField(child=serializers.CharField())
    is_registered   = serializers.BooleanField()


# ---------------------------------------------------------------------------
# Audit log
# ---------------------------------------------------------------------------

class ProviderSwitchLogSerializer(serializers.ModelSerializer):
    from_provider  = serializers.SerializerMethodField()
    to_provider    = serializers.SerializerMethodField()
    from_label     = serializers.SerializerMethodField()
    to_label       = serializers.SerializerMethodField()
    initiated_by_username = serializers.SerializerMethodField()

    class Meta:
        model  = ProviderSwitchLog
        fields = [
            "id",
            "event_type",
            "status",
            "from_account_id",
            "from_provider",
            "from_label",
            "to_account_id",
            "to_provider",
            "to_label",
            "initiated_by_username",
            "idempotency_key",
            "created_at",
        ]
        read_only_fields = fields

    def get_from_provider(self, obj):  return obj.from_account.provider if obj.from_account_id else None
    def get_to_provider(self, obj):    return obj.to_account.provider   if obj.to_account_id   else None
    def get_from_label(self, obj):     return (obj.from_account.label or obj.from_account.phone_number or "") if obj.from_account_id else None
    def get_to_label(self, obj):       return (obj.to_account.label   or obj.to_account.phone_number   or "") if obj.to_account_id   else None

    def get_initiated_by_username(self, obj):
        try:
            return obj.initiated_by.username if obj.initiated_by_id else None
        except Exception:
            return None


# ---------------------------------------------------------------------------
# Connection status (live, no credentials)
# ---------------------------------------------------------------------------

class ConnectionStatusSerializer(serializers.Serializer):
    account_id    = serializers.UUIDField()
    provider      = serializers.CharField()
    connected     = serializers.BooleanField()
    status_label  = serializers.CharField()
    detail        = serializers.CharField()
    http_status   = serializers.IntegerField()
    response_text = serializers.CharField()
