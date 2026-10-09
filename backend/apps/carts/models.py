
from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Q


class Cart(models.Model):

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="cart",
        verbose_name="Пользователь",
    )
    session_key = models.CharField(
        "Ключ сессии (аноним)",
        max_length=40,
        null=True,
        blank=True,
        unique=True,
        db_index=True,
    )
    created_at = models.DateTimeField("Создана", auto_now_add=True)
    updated_at = models.DateTimeField("Обновлена", auto_now=True)

    class Meta:
        verbose_name = "Корзина"
        verbose_name_plural = "Корзины"
        constraints = [
            models.CheckConstraint(
                condition=(
                    (Q(user__isnull=False) & Q(session_key__isnull=True))
                    | (Q(user__isnull=True) & Q(session_key__isnull=False))
                ),
                name="cart_owner_xor_session_key",
            ),
        ]

    def __str__(self) -> str:
        owner = f"user={self.user_id}" if self.user_id else f"session={self.session_key}"
        return f"Cart({owner})"


class CartItem(models.Model):

    cart = models.ForeignKey(
        Cart,
        on_delete=models.CASCADE,
        related_name="items",
        verbose_name="Корзина",
    )
    sku = models.ForeignKey(
        "catalog.SKU",
        on_delete=models.CASCADE,
        related_name="cart_items",
        verbose_name="SKU",
    )
    quantity = models.PositiveIntegerField(
        "Количество",
        validators=[MinValueValidator(1)],
    )
    created_at = models.DateTimeField("Добавлена", auto_now_add=True)
    updated_at = models.DateTimeField("Обновлена", auto_now=True)

    class Meta:
        verbose_name = "Позиция корзины"
        verbose_name_plural = "Позиции корзины"
        ordering = ["created_at", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["cart", "sku"],
                name="unique_cart_sku",
            ),
        ]

    def __str__(self) -> str:
        return f"CartItem(cart={self.cart_id}, sku={self.sku_id}, qty={self.quantity})"