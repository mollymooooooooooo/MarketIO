
from typing import Any

from django.db import transaction
from django.db.models.signals import m2m_changed, post_save
from django.dispatch import receiver

from apps.catalog.models import SKU, Product
from apps.catalog.tasks import update_product_embedding


def _enqueue_embedding_update(product_id: int) -> None:
    transaction.on_commit(lambda: update_product_embedding.delay(product_id))


@receiver(post_save, sender=Product)
def schedule_product_embedding_on_product_save(
    sender: type[Product],
    instance: Product,
    **kwargs: Any,
) -> None:
    _enqueue_embedding_update(instance.pk)


@receiver(m2m_changed, sender=SKU.attributes.through)
def schedule_product_embedding_on_sku_attributes_change(
    sender: Any,
    instance: SKU,
    action: str,
    **kwargs: Any,
) -> None:
    if action in ("post_add", "post_remove", "post_clear") and instance.product_id:
        _enqueue_embedding_update(instance.product_id)