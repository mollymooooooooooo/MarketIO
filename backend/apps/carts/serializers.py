
from decimal import Decimal

from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from apps.carts.models import Cart, CartItem
from apps.catalog.serializers import ProductAttributeValueSerializer


class CartItemSerializer(serializers.ModelSerializer):
    sku_id = serializers.IntegerField(source="sku.id", read_only=True)
    sku_code = serializers.CharField(source="sku.sku_code", read_only=True)
    product_id = serializers.IntegerField(source="sku.product.id", read_only=True)
    product_name = serializers.CharField(source="sku.product.name", read_only=True)
    product_slug = serializers.SlugField(source="sku.product.slug", read_only=True)
    vendor_name = serializers.CharField(source="sku.product.vendor.name", read_only=True)
    unit_price = serializers.DecimalField(
        source="sku.price",
        max_digits=12,
        decimal_places=2,
        read_only=True,
    )
    available_stock = serializers.IntegerField(source="sku.stock", read_only=True)
    attributes = ProductAttributeValueSerializer(source="sku.attributes", many=True, read_only=True)
    subtotal = serializers.SerializerMethodField()

    class Meta:
        model = CartItem
        fields = (
            "id",
            "sku_id",
            "sku_code",
            "product_id",
            "product_name",
            "product_slug",
            "vendor_name",
            "unit_price",
            "available_stock",
            "attributes",
            "quantity",
            "subtotal",
        )
        read_only_fields = fields

    @extend_schema_field(serializers.DecimalField(max_digits=12, decimal_places=2))
    def get_subtotal(self, obj: CartItem) -> str:
        return str(obj.sku.price * obj.quantity)


class CartSerializer(serializers.ModelSerializer):
    items = CartItemSerializer(many=True, read_only=True)
    total_items = serializers.SerializerMethodField()
    total_amount = serializers.SerializerMethodField()

    class Meta:
        model = Cart
        fields = ("id", "items", "total_items", "total_amount")
        read_only_fields = fields

    def get_total_items(self, obj: Cart) -> int:
        return sum(item.quantity for item in obj.items.all())

    @extend_schema_field(serializers.DecimalField(max_digits=12, decimal_places=2))
    def get_total_amount(self, obj: Cart) -> str:
        total = sum((item.sku.price * item.quantity for item in obj.items.all()), Decimal("0.00"))
        return str(total)


class CartItemAddSerializer(serializers.Serializer):
    sku_id = serializers.IntegerField(min_value=1)
    quantity = serializers.IntegerField(min_value=1, default=1)


class CartItemUpdateSerializer(serializers.Serializer):
    quantity = serializers.IntegerField(min_value=1)