
import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    initial = True

    dependencies = [
        ("catalog", "0002_initial"),
        ("vendors", "0001_initial"),
    ]

    operations = [
        migrations.AddField(
            model_name="product",
            name="vendor",
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.PROTECT,
                related_name="products",
                to="vendors.vendor",
                verbose_name="Продавец",
            ),
        ),
        migrations.AddField(
            model_name="productattributevalue",
            name="attribute",
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.CASCADE,
                related_name="values",
                to="catalog.productattribute",
                verbose_name="Атрибут",
            ),
        ),
        migrations.AddField(
            model_name="productembedding",
            name="product",
            field=models.OneToOneField(
                on_delete=django.db.models.deletion.CASCADE,
                related_name="product_embedding",
                to="catalog.product",
                verbose_name="Товар",
            ),
        ),
        migrations.AddField(
            model_name="sku",
            name="attributes",
            field=models.ManyToManyField(
                blank=True,
                related_name="skus",
                to="catalog.productattributevalue",
                verbose_name="Значения атрибутов",
            ),
        ),
        migrations.AddField(
            model_name="sku",
            name="product",
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.CASCADE,
                related_name="skus",
                to="catalog.product",
                verbose_name="Товар",
            ),
        ),
        migrations.AddIndex(
            model_name="category",
            index=models.Index(fields=["parent", "name"], name="category_parent_name_idx"),
        ),
        migrations.AddIndex(
            model_name="product",
            index=models.Index(fields=["is_active", "category"], name="product_active_cat_idx"),
        ),
        migrations.AddIndex(
            model_name="product",
            index=models.Index(fields=["is_active", "vendor"], name="product_active_vendor_idx"),
        ),
        migrations.AddIndex(
            model_name="product",
            index=models.Index(fields=["-created_at"], name="product_created_desc_idx"),
        ),
        migrations.AddConstraint(
            model_name="productattributevalue",
            constraint=models.UniqueConstraint(
                fields=("attribute", "value"), name="unique_attribute_value"
            ),
        ),
        migrations.AddIndex(
            model_name="sku",
            index=models.Index(
                fields=["product", "is_active", "price"], name="sku_prod_active_price_idx"
            ),
        ),
        migrations.AddIndex(
            model_name="sku",
            index=models.Index(fields=["price"], name="sku_price_idx"),
        ),
    ]
