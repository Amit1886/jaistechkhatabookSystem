from rest_framework import serializers

from .models import DailyCashSummary, PaymentTransaction


class PaymentTransactionSerializer(serializers.ModelSerializer):
    class Meta:
        model = PaymentTransaction
        # Provider/debug payloads are intentionally not a public API surface.
        fields = ["id", "order", "invoice", "mode", "provider", "status", "amount", "currency", "external_ref", "gateway_order_id", "provider_payment_id", "created_at", "settled_at"]
        read_only_fields = fields


class DailyCashSummarySerializer(serializers.ModelSerializer):
    class Meta:
        model = DailyCashSummary
        fields = "__all__"
