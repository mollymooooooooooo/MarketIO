
import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    initial = True

    dependencies = [
        ("analytics", "0001_initial"),
        ("vendors", "0001_initial"),
    ]

    operations = [
        migrations.CreateModel(
            name="VendorSummary",
            fields=[
                (
                    "vendor",
                    models.OneToOneField(
                        db_column="vendor_id",
                        on_delete=django.db.models.deletion.DO_NOTHING,
                        primary_key=True,
                        related_name="analytics_summary",
                        serialize=False,
                        to="vendors.vendor",
                    ),
                ),
                ("total_revenue", models.DecimalField(decimal_places=2, max_digits=14)),
                ("total_orders", models.IntegerField()),
                ("avg_order_value", models.DecimalField(decimal_places=2, max_digits=14)),
                ("conversion_rate", models.DecimalField(decimal_places=2, max_digits=5)),
            ],
            options={
                "verbose_name": "Сводка по продавцу (MV)",
                "verbose_name_plural": "Сводки по продавцам (MV)",
                "db_table": "mv_vendor_summary",
                "managed": False,
            },
        ),
        migrations.CreateModel(
            name="VendorTopSKU",
            fields=[
                ("row_id", models.CharField(max_length=64, primary_key=True, serialize=False)),
                ("units_sold", models.IntegerField()),
                ("revenue", models.DecimalField(decimal_places=2, max_digits=14)),
                ("rank", models.IntegerField()),
            ],
            options={
                "verbose_name": "Топ SKU продавца (MV)",
                "verbose_name_plural": "Топ SKU продавцов (MV)",
                "db_table": "mv_vendor_top_skus",
                "ordering": ["rank"],
                "managed": False,
            },
        ),
    ]
