
import uuid

from django.db import models


class Payment(models.Model):

    class Status(models.TextChoices):
        PENDING = "pending", "В обработке"
        SUCCEEDED = "succeeded", "Успешно"
        FAILED = "failed", "Ошибка оплаты"
        REFUNDED = "refunded", "Возврат"

    order = models.ForeignKey(
        "orders.Order",
        on_delete=models.PROTECT,
        related_name="payments",
        verbose_name="Заказ",
    )
    amount = models.DecimalField("Сумма", max_digits=12, decimal_places=2)
    status = models.CharField(
        "Статус платежа",
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
        db_index=True,
    )
    provider = models.CharField("Платежный провайдер", max_length=64, default="mock_gateway")
    transaction_id = models.UUIDField(
        "ID транзакции",
        default=uuid.uuid4,
        unique=True,
        editable=False,
    )
    failure_reason = models.TextField("Причина ошибки", blank=True, default="")
    created_at = models.DateTimeField("Создан", auto_now_add=True)
    updated_at = models.DateTimeField("Обновлен", auto_now=True)

    class Meta:
        verbose_name = "Платеж"
        verbose_name_plural = "Платежи"
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["order", "-created_at"], name="payment_order_created_idx"),
        ]

    def __str__(self) -> str:
        return f"Payment {self.transaction_id} ({self.status}) — {self.amount}"