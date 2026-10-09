
from django.conf import settings
from django.db import models


class Notification(models.Model):

    class Type(models.TextChoices):
        ORDER_STATUS = "order_status", "Изменение статуса заказа"
        NEW_ORDER = "new_order", "Новый заказ"
        VENDOR_APPLICATION = "vendor_application", "Заявка на верификацию продавца"
        VENDOR_APPROVED = "vendor_approved", "Магазин верифицирован"
        VENDOR_REJECTED = "vendor_rejected", "Заявка магазина отклонена"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="notifications",
        verbose_name="Получатель",
    )
    type = models.CharField(
        "Тип события",
        max_length=40,
        choices=Type.choices,
        db_index=True,
    )
    payload = models.JSONField("Полезная нагрузка", default=dict)
    is_read = models.BooleanField("Прочитано", default=False, db_index=True)
    created_at = models.DateTimeField("Создано", auto_now_add=True)

    class Meta:
        verbose_name = "Уведомление"
        verbose_name_plural = "Уведомления"
        ordering = ["-created_at", "-id"]
        indexes = [
            models.Index(
                fields=["user", "is_read", "-created_at"],
                name="notif_user_read_created_idx",
            ),
            models.Index(
                fields=["user", "-created_at"],
                name="notif_user_created_idx",
            ),
        ]

    def __str__(self) -> str:
        return f"Notification#{self.pk}({self.type} -> user={self.user_id})"