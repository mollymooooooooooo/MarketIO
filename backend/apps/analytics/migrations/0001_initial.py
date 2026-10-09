
from django.db import migrations, models


class Migration(migrations.Migration):

    initial = True

    dependencies = []

    operations = [
        migrations.CreateModel(
            name="VendorSalesDaily",
            fields=[
                ("row_id", models.CharField(max_length=64, primary_key=True, serialize=False)),
                ("date", models.DateField()),
                ("orders_count", models.IntegerField()),
                ("units_sold", models.IntegerField()),
                ("revenue", models.DecimalField(decimal_places=2, max_digits=14)),
            ],
            options={
                "verbose_name": "Дневные продажи продавца (MV)",
                "verbose_name_plural": "Дневные продажи продавцов (MV)",
                "db_table": "mv_vendor_sales_daily",
                "ordering": ["-date"],
                "managed": False,
            },
        ),
    ]
