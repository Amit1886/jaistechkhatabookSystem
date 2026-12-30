from rest_framework import serializers

from .models import (
    POSTerminal,
    POSSession,
    POSCashMovement,
    POSCustomerDisplayState,
    POSHoldBill,
    POSReprintLog,
)


class POSTerminalSerializer(serializers.ModelSerializer):
    assigned_staff_names = serializers.SerializerMethodField()
    warehouse_name = serializers.CharField(source="warehouse.name", read_only=True)

    class Meta:
        model = POSTerminal
        fields = "__all__"

    def get_assigned_staff_names(self, obj):
        return [u.get_full_name() or u.username for u in obj.assigned_staff.all()]


class POSCashMovementSerializer(serializers.ModelSerializer):
    performed_by_name = serializers.CharField(source="performed_by.username", read_only=True)
    authorized_by_name = serializers.CharField(source="authorized_by.username", read_only=True)

    class Meta:
        model = POSCashMovement
        fields = "__all__"


class POSSessionSerializer(serializers.ModelSerializer):
    terminal_name = serializers.CharField(source="terminal.name", read_only=True)
    terminal_code = serializers.CharField(source="terminal.terminal_id", read_only=True)
    cashier_name = serializers.CharField(source="cashier.username", read_only=True)
    cash_movements = POSCashMovementSerializer(many=True, read_only=True)

    class Meta:
        model = POSSession
        fields = "__all__"


class POSCustomerDisplayStateSerializer(serializers.ModelSerializer):
    terminal_name = serializers.CharField(source="terminal.name", read_only=True)

    class Meta:
        model = POSCustomerDisplayState
        fields = "__all__"


class POSHoldBillSerializer(serializers.ModelSerializer):
    class Meta:
        model = POSHoldBill
        fields = "__all__"


class POSReprintLogSerializer(serializers.ModelSerializer):
    class Meta:
        model = POSReprintLog
        fields = "__all__"
