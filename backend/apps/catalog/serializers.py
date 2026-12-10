
from decimal import Decimal
from typing import Any

from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from apps.catalog.models import (
    SKU,
    Category,
    Product,
    ProductAttribute,
    ProductAttributeValue,
)
from apps.catalog.services.catalog import CatalogService


class CategorySerializer(serializers.ModelSerializer):

    full_path = serializers.SerializerMethodField()

    class Meta:
        model = Category
        fields = ("id", "name", "slug", "parent", "description", "full_path")
        read_only_fields = ("id", "full_path")

    def get_full_path(self, obj: Category) -> str:
        return obj.get_full_path()


class CategoryTreeSerializer(serializers.Serializer):

    id = serializers.IntegerField()
    name = serializers.CharField()
    slug = serializers.SlugField()
    description = serializers.CharField()
    children = serializers.ListField(child=serializers.DictField())


class ProductAttributeValueSerializer(serializers.ModelSerializer):
    attribute_id = serializers.IntegerField(source="attribute.id", read_only=True)
    attribute_name = serializers.CharField(source="attribute.name", read_only=True)

    class Meta:
        model = ProductAttributeValue
        fields = ("id", "attribute_id", "attribute_name", "value")


class ProductAttributeSerializer(serializers.ModelSerializer):
    values = ProductAttributeValueSerializer(many=True, read_only=True)

    class Meta:
        model = ProductAttribute
        fields = ("id", "name", "slug", "values")


class SKUSerializer(serializers.ModelSerializer):

    attributes = ProductAttributeValueSerializer(many=True, read_only=True)

    class Meta:
        model = SKU
        fields = (
            "id",
            "sku_code",
            "price",
            "stock",
            "is_active",
            "attributes",
            "created_at",
            "updated_at",
        )
        read_only_fields = fields


class SKUInputSerializer(serializers.Serializer):

    sku_code = serializers.CharField(max_length=64)
    price = serializers.DecimalField(
        max_digits=12,
        decimal_places=2,
        min_value=Decimal("0.01"),
    )
    stock = serializers.IntegerField(min_value=0, default=0)
    is_active = serializers.BooleanField(default=True)
    attribute_value_ids = serializers.ListField(
        child=serializers.IntegerField(min_value=1),
        required=False,
        default=list,
    )

    def validate_attribute_value_ids(self, value: list[int]) -> list[int]:
        return CatalogService.validate_attribute_value_ids(value)


class SKUUpdateSerializer(serializers.Serializer):

    sku_code = serializers.CharField(max_length=64, required=False)
    price = serializers.DecimalField(
        max_digits=12,
        decimal_places=2,
        min_value=Decimal("0.01"),
        required=False,
    )
    stock = serializers.IntegerField(min_value=0, required=False)
    is_active = serializers.BooleanField(required=False)
    attribute_value_ids = serializers.ListField(
        child=serializers.IntegerField(min_value=1),
        required=False,
    )

    def validate_attribute_value_ids(self, value: list[int]) -> list[int]:
        return CatalogService.validate_attribute_value_ids(value)


class ProductVendorBriefSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    name = serializers.CharField()
    slug = serializers.SlugField()
    rating = serializers.DecimalField(max_digits=3, decimal_places=2)


class ProductSerializer(serializers.ModelSerializer):

    category = CategorySerializer(read_only=True)
    vendor = ProductVendorBriefSerializer(read_only=True)
    skus = SKUSerializer(many=True, read_only=True)
    min_price = serializers.SerializerMethodField()
    max_price = serializers.SerializerMethodField()
    total_stock = serializers.SerializerMethodField()
    avg_rating = serializers.SerializerMethodField()
    reviews_count = serializers.SerializerMethodField()

    class Meta:
        model = Product
        fields = (
            "id",
            "name",
            "slug",
            "description",
            "image_url",
            "is_active",
            "category",
            "vendor",
            "min_price",
            "max_price",
            "total_stock",
            "avg_rating",
            "reviews_count",
            "skus",
            "created_at",
            "updated_at",
        )
        read_only_fields = fields

    def _active_skus(self, obj: Product) -> list[SKU]:
        return [sku for sku in obj.skus.all() if sku.is_active]

    @extend_schema_field(serializers.DecimalField(max_digits=12, decimal_places=2, allow_null=True))
    def get_min_price(self, obj: Product) -> str | None:
        active = self._active_skus(obj)
        if not active:
            return None
        return str(min(sku.price for sku in active))

    @extend_schema_field(serializers.DecimalField(max_digits=12, decimal_places=2, allow_null=True))
    def get_max_price(self, obj: Product) -> str | None:
        active = self._active_skus(obj)
        if not active:
            return None
        return str(max(sku.price for sku in active))

    def get_total_stock(self, obj: Product) -> int:
        return sum(sku.stock for sku in self._active_skus(obj))

    def get_avg_rating(self, obj: Product) -> float:
        raw = getattr(obj, "avg_rating", 0.0) or 0.0
        return round(float(raw), 2)

    def get_reviews_count(self, obj: Product) -> int:
        return int(getattr(obj, "reviews_count", 0) or 0)


class ProductCreateSerializer(serializers.Serializer):

    name = serializers.CharField(max_length=255)
    slug = serializers.SlugField(max_length=280, required=False, allow_blank=True)
    description = serializers.CharField(required=False, allow_blank=True, default="")
    image_url = serializers.URLField(max_length=500, required=False, allow_blank=True, default="")
    category_id = serializers.PrimaryKeyRelatedField(
        queryset=Category.objects.all(),
        source="category",
    )
    is_active = serializers.BooleanField(default=True)
    skus = SKUInputSerializer(many=True, required=False, default=list)

    def validate_skus(self, value: list[dict[str, Any]]) -> list[dict[str, Any]]:
        codes = [item["sku_code"].strip() for item in value]
        if len(codes) != len(set(codes)):
            raise serializers.ValidationError("Артикулы sku_code внутри запроса должны быть уникальны.")
        return value


class ProductUpdateSerializer(serializers.Serializer):

    name = serializers.CharField(max_length=255, required=False)
    slug = serializers.SlugField(max_length=280, required=False, allow_blank=True)
    description = serializers.CharField(required=False, allow_blank=True)
    image_url = serializers.URLField(max_length=500, required=False, allow_blank=True)
    category_id = serializers.PrimaryKeyRelatedField(
        queryset=Category.objects.all(),
        source="category",
        required=False,
    )
    is_active = serializers.BooleanField(required=False)


class SemanticProductSerializer(ProductSerializer):

    similarity = serializers.SerializerMethodField()

    class Meta(ProductSerializer.Meta):
        fields = (*ProductSerializer.Meta.fields, "similarity")
        read_only_fields = fields

    @extend_schema_field(serializers.FloatField(allow_null=True))
    def get_similarity(self, obj: Product) -> float | None:
        distance = getattr(obj, "distance", None)
        if distance is None:
            return None
        return round(1.0 - float(distance), 4)


class SemanticSearchResponseSerializer(serializers.Serializer):

    query = serializers.CharField(required=False, allow_blank=True)
    mode = serializers.ChoiceField(
        choices=["semantic", "fts_fallback", "category_fallback", "popular_fallback"]
    )
    count = serializers.IntegerField()
    results = SemanticProductSerializer(many=True)