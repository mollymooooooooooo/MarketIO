
from decimal import Decimal

import django_filters
from django.db.models import Exists, OuterRef, QuerySet

from apps.catalog.models import SKU, Category, Product
from apps.catalog.services.catalog import get_category_descendant_ids
from apps.catalog.services.search import apply_fulltext_search


class ProductFilter(django_filters.FilterSet):

    category = django_filters.CharFilter(method="filter_category")
    vendor = django_filters.CharFilter(method="filter_vendor")
    price_min = django_filters.NumberFilter(method="noop_filter")
    price_max = django_filters.NumberFilter(method="noop_filter")
    in_stock = django_filters.BooleanFilter(method="noop_filter")
    q = django_filters.CharFilter(method="filter_search")

    class Meta:
        model = Product
        fields = ("category", "vendor", "price_min", "price_max", "in_stock", "q")

    def noop_filter(self, queryset: QuerySet[Product], name: str, value) -> QuerySet[Product]:
        return queryset

    def filter_category(self, queryset: QuerySet[Product], name: str, value: str) -> QuerySet[Product]:
        raw = value.strip()
        if not raw:
            return queryset
        if raw.isdigit():
            category = Category.objects.filter(id=int(raw)).first()
        else:
            category = Category.objects.filter(slug=raw).first()
        if category is None:
            return queryset.none()
        descendant_ids = get_category_descendant_ids(category.id)
        return queryset.filter(category_id__in=descendant_ids)

    def filter_vendor(self, queryset: QuerySet[Product], name: str, value: str) -> QuerySet[Product]:
        raw = value.strip()
        if not raw:
            return queryset
        if raw.isdigit():
            return queryset.filter(vendor_id=int(raw))
        return queryset.filter(vendor__slug=raw)

    def filter_search(self, queryset: QuerySet[Product], name: str, value: str) -> QuerySet[Product]:
        return apply_fulltext_search(queryset, value)

    def filter_queryset(self, queryset: QuerySet[Product]) -> QuerySet[Product]:
        queryset = super().filter_queryset(queryset)

        price_min: Decimal | None = self.form.cleaned_data.get("price_min")
        price_max: Decimal | None = self.form.cleaned_data.get("price_max")
        in_stock: bool | None = self.form.cleaned_data.get("in_stock")

        if price_min is not None or price_max is not None or in_stock is not None:
            sku_qs = SKU.objects.filter(product_id=OuterRef("pk"), is_active=True)
            if price_min is not None:
                sku_qs = sku_qs.filter(price__gte=price_min)
            if price_max is not None:
                sku_qs = sku_qs.filter(price__lte=price_max)
            if in_stock is True:
                sku_qs = sku_qs.filter(stock__gt=0)
            elif in_stock is False:
                sku_qs = sku_qs.filter(stock=0)
            queryset = queryset.filter(Exists(sku_qs))

        return queryset