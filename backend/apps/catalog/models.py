
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models
from pgvector.django import VectorField


class Category(models.Model):

    name = models.CharField("Название", max_length=200)
    slug = models.SlugField("Slug", max_length=220, unique=True, db_index=True)
    parent = models.ForeignKey(
        "self",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="children",
        verbose_name="Родительская категория",
    )
    description = models.TextField("Описание", blank=True, default="")
    created_at = models.DateTimeField("Создана", auto_now_add=True)

    class Meta:
        verbose_name = "Категория"
        verbose_name_plural = "Категории"
        ordering = ["name"]
        indexes = [
            models.Index(fields=["parent", "name"], name="category_parent_name_idx"),
        ]

    def __str__(self) -> str:
        return self.name

    def clean(self) -> None:
        ancestor = self.parent
        while ancestor is not None:
            if self.pk is not None and ancestor.pk == self.pk:
                raise ValidationError({"parent": "Нельзя указать категорию или её потомка как родителя."})
            ancestor = ancestor.parent

    def get_full_path(self, separator: str = " / ") -> str:
        parts: list[str] = [self.name]
        current = self.parent
        visited: set[int] = {self.pk} if self.pk is not None else set()
        while current is not None and current.pk not in visited:
            visited.add(current.pk)
            parts.append(current.name)
            current = current.parent
        return separator.join(reversed(parts))


class ProductAttribute(models.Model):

    name = models.CharField("Название атрибута", max_length=120, unique=True)
    slug = models.SlugField("Slug", max_length=140, unique=True, db_index=True)

    class Meta:
        verbose_name = "Атрибут товара"
        verbose_name_plural = "Атрибуты товаров"
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name


class ProductAttributeValue(models.Model):

    attribute = models.ForeignKey(
        ProductAttribute,
        on_delete=models.CASCADE,
        related_name="values",
        verbose_name="Атрибут",
    )
    value = models.CharField("Значение", max_length=120)

    class Meta:
        verbose_name = "Значение атрибута"
        verbose_name_plural = "Значения атрибутов"
        ordering = ["attribute__name", "value"]
        constraints = [
            models.UniqueConstraint(
                fields=["attribute", "value"],
                name="unique_attribute_value",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.attribute.name}: {self.value}"


class Product(models.Model):

    name = models.CharField("Название", max_length=255)
    slug = models.SlugField("Slug", max_length=280, unique=True, db_index=True)
    description = models.TextField("Описание", blank=True, default="")
    image_url = models.URLField("URL изображения", max_length=500, blank=True, default="")
    category = models.ForeignKey(
        Category,
        on_delete=models.PROTECT,
        related_name="products",
        verbose_name="Категория",
        db_index=True,
    )
    vendor = models.ForeignKey(
        "vendors.Vendor",
        on_delete=models.PROTECT,
        related_name="products",
        verbose_name="Продавец",
        db_index=True,
    )
    is_active = models.BooleanField("Активен", default=True, db_index=True)
    created_at = models.DateTimeField("Создан", auto_now_add=True)
    updated_at = models.DateTimeField("Обновлен", auto_now=True)

    class Meta:
        verbose_name = "Товар"
        verbose_name_plural = "Товары"
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["is_active", "category"], name="product_active_cat_idx"),
            models.Index(fields=["is_active", "vendor"], name="product_active_vendor_idx"),
            models.Index(fields=["-created_at"], name="product_created_desc_idx"),
        ]

    def __str__(self) -> str:
        return self.name


class SKU(models.Model):

    product = models.ForeignKey(
        Product,
        on_delete=models.CASCADE,
        related_name="skus",
        verbose_name="Товар",
    )
    attributes = models.ManyToManyField(
        ProductAttributeValue,
        related_name="skus",
        blank=True,
        verbose_name="Значения атрибутов",
    )
    price = models.DecimalField(
        "Цена",
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
        db_index=True,
    )
    stock = models.PositiveIntegerField("Остаток на складе", default=0)
    sku_code = models.CharField("Артикул (SKU)", max_length=64, unique=True, db_index=True)
    is_active = models.BooleanField("Активен", default=True, db_index=True)
    created_at = models.DateTimeField("Создан", auto_now_add=True)
    updated_at = models.DateTimeField("Обновлен", auto_now=True)

    class Meta:
        verbose_name = "SKU (вариант товара)"
        verbose_name_plural = "SKU (варианты товаров)"
        ordering = ["price", "id"]
        indexes = [
            models.Index(fields=["product", "is_active", "price"], name="sku_prod_active_price_idx"),
            models.Index(fields=["price"], name="sku_price_idx"),
        ]

    def __str__(self) -> str:
        return f"{self.sku_code} ({self.price})"


class ProductEmbedding(models.Model):

    product = models.OneToOneField(
        Product,
        on_delete=models.CASCADE,
        related_name="product_embedding",
        verbose_name="Товар",
    )
    embedding = VectorField("Эмбеддинг (384 dim)", dimensions=384)
    updated_at = models.DateTimeField("Обновлен", auto_now=True)

    class Meta:
        verbose_name = "Эмбеддинг товара"
        verbose_name_plural = "Эмбеддинги товаров"

    def __str__(self) -> str:
        return f"Embedding(product_id={self.product_id})"