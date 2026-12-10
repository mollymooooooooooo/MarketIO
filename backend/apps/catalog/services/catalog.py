
from collections import defaultdict
from decimal import Decimal
from typing import Any

import structlog
from django.db import IntegrityError, transaction
from django.db.models import (
    Avg,
    Count,
    DecimalField,
    FloatField,
    IntegerField,
    OuterRef,
    Prefetch,
    QuerySet,
    Subquery,
    Value,
)
from django.db.models.functions import Coalesce
from rest_framework.exceptions import ValidationError

from apps.catalog.models import SKU, Category, Product, ProductAttributeValue
from apps.reviews.models import Review
from apps.vendors.models import Vendor
from apps.vendors.services import transliterate_slug

logger = structlog.get_logger("apps.catalog")


def build_unique_product_slug(raw_value: str, *, exclude_pk: int | None = None) -> str:
    base_slug = transliterate_slug(raw_value, fallback="product")
    candidate = base_slug
    counter = 2

    qs = Product.objects.all()
    if exclude_pk is not None:
        qs = qs.exclude(pk=exclude_pk)

    while qs.filter(slug=candidate).exists():
        candidate = f"{base_slug}-{counter}"
        counter += 1
    return candidate


def get_category_descendant_ids(root_category_id: int) -> list[int]:
    children_map: dict[int | None, list[int]] = defaultdict(list)
    for cat_id, parent_id in Category.objects.values_list("id", "parent_id"):
        children_map[parent_id].append(cat_id)

    result: list[int] = []
    stack = [root_category_id]
    visited: set[int] = set()
    while stack:
        current = stack.pop()
        if current in visited:
            continue
        visited.add(current)
        result.append(current)
        stack.extend(children_map.get(current, []))
    return result


def build_product_queryset(*, base_qs: QuerySet[Product] | None = None) -> QuerySet[Product]:
    qs = base_qs if base_qs is not None else Product.objects.all()

    review_base = Review.objects.filter(product_id=OuterRef("pk")).values("product_id")
    avg_rating_sq = Subquery(
        review_base.annotate(avg=Avg("rating")).values("avg")[:1],
        output_field=FloatField(),
    )
    reviews_count_sq = Subquery(
        review_base.annotate(cnt=Count("id")).values("cnt")[:1],
        output_field=IntegerField(),
    )
    min_price_sq = Subquery(
        SKU.objects.filter(product_id=OuterRef("pk"), is_active=True)
        .order_by("price")
        .values("price")[:1],
        output_field=DecimalField(max_digits=12, decimal_places=2),
    )

    sku_prefetch = Prefetch(
        "skus",
        queryset=SKU.objects.prefetch_related("attributes__attribute").order_by("price", "id"),
    )

    return (
        qs.select_related(
            "category",
            "category__parent",
            "vendor",
            "vendor__owner",
            "product_embedding",
        )
        .prefetch_related(sku_prefetch)
        .annotate(
            avg_rating=Coalesce(avg_rating_sq, Value(0.0), output_field=FloatField()),
            reviews_count=Coalesce(reviews_count_sq, Value(0), output_field=IntegerField()),
            min_price=min_price_sq,
        )
    )


class CatalogService:

    @staticmethod
    def _create_skus_for_product(product: Product, skus_data: list[dict[str, Any]]) -> list[SKU]:
        created_skus: list[SKU] = []
        for item in skus_data:
            attr_ids: list[int] = item.get("attribute_value_ids", [])
            try:
                sku = SKU.objects.create(
                    product=product,
                    sku_code=item["sku_code"].strip(),
                    price=item["price"],
                    stock=item.get("stock", 0),
                    is_active=item.get("is_active", True),
                )
            except IntegrityError as exc:
                raise ValidationError(
                    {"sku_code": f"Артикул '{item['sku_code']}' уже используется."}
                ) from exc

            if attr_ids:
                sku.attributes.set(attr_ids)
            created_skus.append(sku)
        return created_skus

    @classmethod
    @transaction.atomic
    def create_product(
        cls,
        *,
        vendor: Vendor,
        category: Category,
        name: str,
        description: str = "",
        image_url: str = "",
        slug: str | None = None,
        is_active: bool = True,
        skus_data: list[dict[str, Any]] | None = None,
    ) -> Product:
        clean_name = name.strip()
        resolved_slug = (
            transliterate_slug(slug, fallback="product")
            if slug and slug.strip()
            else build_unique_product_slug(clean_name)
        )

        try:
            product = Product.objects.create(
                vendor=vendor,
                category=category,
                name=clean_name,
                slug=resolved_slug,
                description=description.strip(),
                image_url=image_url.strip(),
                is_active=is_active,
            )
        except IntegrityError as exc:
            raise ValidationError({"slug": "Товар с таким slug уже существует."}) from exc

        if skus_data:
            cls._create_skus_for_product(product, skus_data)

        logger.info(
            "product_created",
            product_id=product.id,
            vendor_id=vendor.id,
            skus_count=len(skus_data or []),
        )
        return build_product_queryset().get(pk=product.pk)

    @staticmethod
    @transaction.atomic
    def update_product(
        *,
        product: Product,
        category: Category | None = None,
        name: str | None = None,
        description: str | None = None,
        image_url: str | None = None,
        slug: str | None = None,
        is_active: bool | None = None,
    ) -> Product:
        locked_product = Product.objects.select_for_update().get(pk=product.pk)
        updated_fields: list[str] = []

        if category is not None:
            locked_product.category = category
            updated_fields.append("category")
        if name is not None:
            locked_product.name = name.strip()
            updated_fields.append("name")
        if description is not None:
            locked_product.description = description.strip()
            updated_fields.append("description")
        if image_url is not None:
            locked_product.image_url = image_url.strip()
            updated_fields.append("image_url")
        if slug is not None and slug.strip():
            locked_product.slug = transliterate_slug(slug, fallback="product")
            updated_fields.append("slug")
        if is_active is not None:
            locked_product.is_active = is_active
            updated_fields.append("is_active")

        if updated_fields:
            updated_fields.append("updated_at")
            try:
                locked_product.save(update_fields=updated_fields)
            except IntegrityError as exc:
                raise ValidationError({"slug": "Товар с таким slug уже существует."}) from exc
            logger.info("product_updated", product_id=locked_product.id, fields=updated_fields)

        return build_product_queryset().get(pk=locked_product.pk)

    @staticmethod
    @transaction.atomic
    def delete_product(*, product: Product) -> None:
        product_id = product.id
        product.delete()
        logger.info("product_deleted", product_id=product_id)

    @staticmethod
    @transaction.atomic
    def create_sku(
        *,
        product: Product,
        sku_code: str,
        price: Decimal,
        stock: int = 0,
        is_active: bool = True,
        attribute_value_ids: list[int] | None = None,
    ) -> SKU:
        try:
            sku = SKU.objects.create(
                product=product,
                sku_code=sku_code.strip(),
                price=price,
                stock=stock,
                is_active=is_active,
            )
        except IntegrityError as exc:
            raise ValidationError({"sku_code": f"Артикул '{sku_code}' уже используется."}) from exc

        if attribute_value_ids:
            sku.attributes.set(attribute_value_ids)

        logger.info("sku_created", sku_id=sku.id, product_id=product.id, sku_code=sku.sku_code)
        return SKU.objects.prefetch_related("attributes__attribute").get(pk=sku.pk)

    @staticmethod
    @transaction.atomic
    def update_sku(
        *,
        sku: SKU,
        sku_code: str | None = None,
        price: Decimal | None = None,
        stock: int | None = None,
        is_active: bool | None = None,
        attribute_value_ids: list[int] | None = None,
    ) -> SKU:
        locked_sku = SKU.objects.select_for_update().get(pk=sku.pk)
        updated_fields: list[str] = []

        if sku_code is not None:
            locked_sku.sku_code = sku_code.strip()
            updated_fields.append("sku_code")
        if price is not None:
            locked_sku.price = price
            updated_fields.append("price")
        if stock is not None:
            locked_sku.stock = stock
            updated_fields.append("stock")
        if is_active is not None:
            locked_sku.is_active = is_active
            updated_fields.append("is_active")

        if updated_fields:
            updated_fields.append("updated_at")
            try:
                locked_sku.save(update_fields=updated_fields)
            except IntegrityError as exc:
                raise ValidationError({"sku_code": "SKU с таким артикулом уже существует."}) from exc

        if attribute_value_ids is not None:
            locked_sku.attributes.set(attribute_value_ids)

        logger.info("sku_updated", sku_id=locked_sku.id, fields=updated_fields)
        return SKU.objects.prefetch_related("attributes__attribute").get(pk=locked_sku.pk)

    @staticmethod
    @transaction.atomic
    def delete_sku(*, sku: SKU) -> None:
        sku_id = sku.id
        sku.delete()
        logger.info("sku_deleted", sku_id=sku_id)

    @staticmethod
    def validate_attribute_value_ids(ids: list[int]) -> list[int]:
        if not ids:
            return []
        unique_ids = list(dict.fromkeys(ids))
        existing_count = ProductAttributeValue.objects.filter(id__in=unique_ids).count()
        if existing_count != len(unique_ids):
            raise ValidationError("Переданы несуществующие ID значений атрибутов.")
        return unique_ids