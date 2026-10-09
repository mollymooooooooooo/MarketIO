
from django.db import models


class VendorSalesDaily(models.Model):

    row_id = models.CharField(max_length=64, primary_key=True)
    vendor = models.ForeignKey(
        "vendors.Vendor",
        on_delete=models.DO_NOTHING,
        db_column="vendor_id",
        related_name="+",
    )
    date = models.DateField()
    orders_count = models.IntegerField()
    units_sold = models.IntegerField()
    revenue = models.DecimalField(max_digits=14, decimal_places=2)

    class Meta:
        managed = False
        db_table = "mv_vendor_sales_daily"
        ordering = ["-date"]
        verbose_name = "Дневные продажи продавца (MV)"
        verbose_name_plural = "Дневные продажи продавцов (MV)"


class VendorTopSKU(models.Model):

    row_id = models.CharField(max_length=64, primary_key=True)
    vendor = models.ForeignKey(
        "vendors.Vendor",
        on_delete=models.DO_NOTHING,
        db_column="vendor_id",
        related_name="+",
    )
    sku = models.ForeignKey(
        "catalog.SKU",
        on_delete=models.DO_NOTHING,
        db_column="sku_id",
        related_name="+",
    )
    units_sold = models.IntegerField()
    revenue = models.DecimalField(max_digits=14, decimal_places=2)
    rank = models.IntegerField()

    class Meta:
        managed = False
        db_table = "mv_vendor_top_skus"
        ordering = ["rank"]
        verbose_name = "Топ SKU продавца (MV)"
        verbose_name_plural = "Топ SKU продавцов (MV)"


class VendorSummary(models.Model):

    vendor = models.OneToOneField(
        "vendors.Vendor",
        on_delete=models.DO_NOTHING,
        primary_key=True,
        db_column="vendor_id",
        related_name="analytics_summary",
    )
    total_revenue = models.DecimalField(max_digits=14, decimal_places=2)
    total_orders = models.IntegerField()
    avg_order_value = models.DecimalField(max_digits=14, decimal_places=2)
    conversion_rate = models.DecimalField(max_digits=5, decimal_places=2)

    class Meta:
        managed = False
        db_table = "mv_vendor_summary"
        verbose_name = "Сводка по продавцу (MV)"
        verbose_name_plural = "Сводки по продавцам (MV)"