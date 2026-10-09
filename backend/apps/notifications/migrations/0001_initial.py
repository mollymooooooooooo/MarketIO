
from django.db import migrations, models


class Migration(migrations.Migration):

    initial = True

    dependencies = []

    operations = [
        migrations.CreateModel(
            name="Notification",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True, primary_key=True, serialize=False, verbose_name="ID"
                    ),
                ),
                (
                    "type",
                    models.CharField(
                        choices=[
                            ("order_status", "Изменение статуса заказа"),
                            ("new_order", "Новый заказ"),
                            ("vendor_application", "Заявка на верификацию продавца"),
                            ("vendor_approved", "Магазин верифицирован"),
                            ("vendor_rejected", "Заявка магазина отклонена"),
                        ],
                        db_index=True,
                        max_length=40,
                        verbose_name="Тип события",
                    ),
                ),
                ("payload", models.JSONField(default=dict, verbose_name="Полезная нагрузка")),
                (
                    "is_read",
                    models.BooleanField(db_index=True, default=False, verbose_name="Прочитано"),
                ),
                ("created_at", models.DateTimeField(auto_now_add=True, verbose_name="Создано")),
            ],
            options={
                "verbose_name": "Уведомление",
                "verbose_name_plural": "Уведомления",
                "ordering": ["-created_at", "-id"],
            },
        ),
    ]
