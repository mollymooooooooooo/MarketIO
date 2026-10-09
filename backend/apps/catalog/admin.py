
from django.contrib import admin
from django.db.models import Count, QuerySet
from django.http import HttpRequest

from apps.catalog.models import (
    SKU,
    Category,
    Product,
    ProductAttribute,
    ProductAttributeValue,
    ProductEmbedding,
)


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "slug", "parent", "created_at")
    list_filter = ("parent",)
    search_fields = ("name", "slug")
    prepopulated_fields = {"slug": ("name",)}
    autocomplete_fields = ("parent",)

    def get_queryset(self, request: HttpRequest) -> QuerySet[Category]:
        return super().get_queryset(request).select_related("parent")


class ProductAttributeValueInline(admin.TabularInline):
    model = ProductAttributeValue
    extra = 1


@admin.register(ProductAttribute)
class ProductAttributeAdmin(admin.ModelAdmin):
    list_display = ("name", "slug")
    search_fields = ("name", "slug")
    prepopulated_fields = {"slug": ("name",)}
    inlines = (ProductAttributeValueInline,)


@admin.register(ProductAttributeValue)
class ProductAttributeValueAdmin(admin.ModelAdmin):

    list_display = ("attribute", "value")
    list_filter = ("attribute",)
    search_fields = ("value", "attribute__name")

    def get_queryset(self, request: HttpRequest) -> QuerySet[ProductAttributeValue]:
        return super().get_queryset(request).select_related("attribute")


class SKUInline(admin.TabularInline):

    model = SKU
    extra = 1
    fields = ("sku_code", "price", "stock", "is_active", "attributes")
    autocomplete_fields = ("attributes",)


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ("name", "vendor", "category", "is_active", "sku_count", "created_at")
    list_filter = ("is_active", "category", "vendor")
    search_fields = ("name", "slug", "description", "vendor__name", "skus__sku_code")
    prepopulated_fields = {"slug": ("name",)}
    autocomplete_fields = ("vendor", "category")
    readonly_fields = ("created_at", "updated_at")
    inlines = (SKUInline,)

    def get_queryset(self, request: HttpRequest) -> QuerySet[Product]:
        return (
            super()
            .get_queryset(request)
            .select_related("vendor", "category")
            .annotate(_sku_count=Count("skus", distinct=True))
        )

    @admin.display(description="SKU", ordering="_sku_count")
    def sku_count(self, obj: Product) -> int:
        return int(getattr(obj, "_sku_count", 0))


@admin.register(ProductEmbedding)
class ProductEmbeddingAdmin(admin.ModelAdmin):

    list_display = ("product", "updated_at")
    search_fields = ("product__name", "product__slug")
    readonly_fields = ("product", "updated_at")
    exclude = ("embedding",)

    def get_queryset(self, request: HttpRequest) -> QuerySet[ProductEmbedding]:
        return super().get_queryset(request).select_related("product")

    def has_add_permission(self, request: HttpRequest) -> bool:
        return False