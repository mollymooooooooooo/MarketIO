
from rest_framework import serializers

from apps.payments.models import Payment


class PaymentSerializer(serializers.ModelSerializer):
    order_status = serializers.CharField(source="order.status", read_only=True)

    class Meta:
        model = Payment
        fields = (
            "id",
            "order",
            "order_status",
            "amount",
            "status",
            "provider",
            "transaction_id",
            "failure_reason",
            "created_at",
        )
        read_only_fields = fields


class PaymentCreateSerializer(serializers.Serializer):
    order_id = serializers.IntegerField(min_value=1)
    provider = serializers.CharField(max_length=64, required=False, default="mock_gateway")
    simulate_failure = serializers.BooleanField(required=False, default=False)