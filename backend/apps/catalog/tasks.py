
import logging

from celery import shared_task

from apps.catalog.models import Product
from apps.catalog.services.embeddings import upsert_product_embedding

celery_logger = logging.getLogger("celery")


@shared_task(
    bind=True,
    name="apps.catalog.tasks.update_product_embedding",
    autoretry_for=(Exception,),
    retry_backoff=True,
    retry_jitter=True,
    max_retries=3,
)
def update_product_embedding(self, product_id: int) -> dict[str, int | bool]:
    record = upsert_product_embedding(product_id)
    celery_logger.info(
        "celery_product_embedding_done",
        extra={"product_id": product_id, "updated": record is not None},
    )
    return {"product_id": product_id, "updated": record is not None}


@shared_task(
    name="apps.catalog.tasks.rebuild_all_product_embeddings",
)
def rebuild_all_product_embeddings() -> dict[str, int]:
    product_ids = list(Product.objects.filter(is_active=True).values_list("id", flat=True))
    for pid in product_ids:
        update_product_embedding.delay(pid)
    celery_logger.info(
        "celery_rebuild_all_embeddings_queued",
        extra={"queued_count": len(product_ids)},
    )
    return {"queued_count": len(product_ids)}