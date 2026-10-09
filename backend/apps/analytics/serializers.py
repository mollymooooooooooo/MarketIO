
from rest_framework import serializers

from apps.analytics.models import VendorTopSKU


class VendorSummarySerializer(serializers.Serializer):
    vendor_id = serializers.IntegerField()
    vendor_name = serializers.CharField()
    total_revenue = serializers.DecimalField(max_digits=14, decimal_places=2)
    total_orders = serializers.IntegerField()
    avg_order_value = serializers.DecimalField(max_digits=14, decimal_places=2)
    conversion_rate = serializers.DecimalField(max_digits=5, decimal_places=2)
    last_refreshed_at = serializers.CharField(allow_null=True)


class SalesQuerySerializer(serializers.Serializer):

    from_date = serializers.DateField(required=False, allow_null=True)
    to_date = serializers.DateField(required=False, allow_null=True)
    granularity = serializers.ChoiceField(choices=["day", "week", "month"], default="day")


class VendorSalesPointSerializer(serializers.Serializer):
    period = serializers.DateField()
    orders_count = serializers.IntegerField()
    units_sold = serializers.IntegerField()
    revenue = serializers.DecimalField(max_digits=14, decimal_places=2)


class VendorSalesResponseSerializer(serializers.Serializer):
    granularity = serializers.ChoiceField(choices=["day", "week", "month"])
    results = VendorSalesPointSerializer(many=True)


class VendorTopSKUSerializer(serializers.ModelSerializer):
    sku_id = serializers.IntegerField(source="sku.id", read_only=True)
    sku_code = serializers.CharField(source="sku.sku_code", read_only=True)
    product_id = serializers.IntegerField(source="sku.product.id", read_only=True)
    product_name = serializers.CharField(source="sku.product.name", read_only=True)
    product_slug = serializers.SlugField(source="sku.product.slug", read_only=True)
    current_price = serializers.DecimalField(
        source="sku.price",
        max_digits=12,
        decimal_places=2,
        read_only=True,
    )
    current_stock = serializers.IntegerField(source="sku.stock", read_only=True)

    class Meta:
        model = VendorTopSKU
        fields = (
            "rank",
            "sku_id",
            "sku_code",
            "product_id",
            "product_name",
            "product_slug",
            "current_price",
            "current_stock",
            "units_sold",
            "revenue",
        )
        read_only_fields = fields


class TopSKUsQuerySerializer(serializers.Serializer):
    limit = serializers.IntegerField(min_value=1, max_value=20, default=20)


class TimeseriesQuerySerializer(serializers.Serializer):
    metric = serializers.ChoiceField(choices=["revenue", "units"], default="revenue")
    period = serializers.CharField(default="30d")


class TimeseriesPointSerializer(serializers.Serializer):
    date = serializers.DateField()
    value = serializers.DecimalField(max_digits=14, decimal_places=2)


class TimeseriesResponseSerializer(serializers.Serializer):
    metric = serializers.ChoiceField(choices=["revenue", "units"])
    period = serializers.CharField()
    from_date = serializers.DateField()
    to_date = serializers.DateField()
    points = TimeseriesPointSerializer(many=True)


class AnalyticsRefreshResponseSerializer(serializers.Serializer):
    status = serializers.CharField()
    task_id = serializers.CharField()
    detail = serializers.CharField()