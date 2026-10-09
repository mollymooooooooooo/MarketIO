
from decimal import Decimal

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models


class Vendor(models.Model):

    class VerificationStatus(models.TextChoices):
        PENDING = "pending", "На проверке"
        APPROVED = "approved", "Подтвержден"
        REJECTED = "rejected", "Отклонен"

    owner = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="vendor_profile",
        verbose_name="Владелец",
    )
    name = models.CharField("Название магазина", max_length=255, unique=True)
    slug = models.SlugField("Slug", max_length=255, unique=True, db_index=True)
    description = models.TextField("Описание", blank=True, default="")
    verification_status = models.CharField(
        "Статус верификации",
        max_length=20,
        choices=VerificationStatus.choices,
        default=VerificationStatus.PENDING,
        db_index=True,
    )
    rating = models.DecimalField(
        "Рейтинг",
        max_digits=3,
        decimal_places=2,
        default=Decimal("0.00"),
        validators=[MinValueValidator(Decimal("0.00")), MaxValueValidator(Decimal("5.00"))],
    )
    created_at = models.DateTimeField("Создан", auto_now_add=True)
    updated_at = models.DateTimeField("Обновлен", auto_now=True)

    class Meta:
        verbose_name = "Продавец"
        verbose_name_plural = "Продавцы"
        ordering = ["-created_at"]
        indexes = [
            models.Index(
                fields=["verification_status", "-rating"],
                name="vendor_status_rating_idx",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.name} [{self.verification_status}]"

    @property
    def is_approved(self) -> bool:
        return self.verification_status == self.VerificationStatus.APPROVED