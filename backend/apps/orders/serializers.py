
from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from apps.orders.models import Order, OrderItem


class ShippingAddressSerializer(serializers.Serializer):

    full_name = serializers.CharField(max_length=200)
    phone = serializers.CharField(max_length=32)
    city = serializers.CharField(max_length=120)
    street = serializers.CharField(max_length=255)
    postal_code = serializers.CharField(max_length=32, required=False, allow_blank=True, default="")
    comment = serializers.CharField(max_length=500, required=False, allow_blank=True, default="")


class OrderCreateSerializer(serializers.Serializer):

    shipping_address = ShippingAddressSerializer()


class OrderItemSerializer(serializers.ModelSerializer):

    sku_id = serializers.IntegerField(source="sku.id", read_only=True)
    sku_code = serializers.CharField(source="sku.sku_code", read_only=True)
    vendor_id = serializers.IntegerField(source="sku.product.vendor_id", read_only=True)
    vendor_name = serializers.CharField(source="sku.product.vendor.name", read_only=True)
    line_total = serializers.SerializerMethodField()

    class Meta:
        model = OrderItem
        fields = (
            "id",
            "sku_id",
            "sku_code",
            "vendor_id",
            "vendor_name",
            "product_name_snapshot",
            "quantity",
            "unit_price",
            "line_total",
        )
        read_only_fields = fields

    @extend_schema_field(serializers.DecimalField(max_digits=12, decimal_places=2))
    def get_line_total(self, obj: OrderItem) -> str:
        return str(obj.line_total)


class OrderSerializer(serializers.ModelSerializer):

    user_id = serializers.IntegerField(source="user.id", read_only=True)
    user_email = serializers.EmailField(source="user.email", read_only=True)
    items = OrderItemSerializer(many=True, read_only=True)

    class Meta:
        model = Order
        fields = (
            "id",
            "user_id",
            "user_email",
            "status",
            "total_amount",
            "shipping_address",
            "items",
            "created_at",
            "updated_at",
        )
        read_only_fields = fields


class OrderStatusUpdateSerializer(serializers.Serializer):

    status = serializers.ChoiceField(choices=Order.Status.choices)