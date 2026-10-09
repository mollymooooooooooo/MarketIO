
import logging
from typing import Any

from celery import shared_task

from apps.analytics.services import AnalyticsService

celery_logger = logging.getLogger("celery")


@shared_task(
    bind=True,
    name="apps.analytics.tasks.refresh_analytics",
    autoretry_for=(Exception,),
    retry_backoff=True,
    max_retries=3,
)
def refresh_analytics(self) -> dict[str, Any]:
    result = AnalyticsService.refresh_materialized_views(concurrently=True)
    celery_logger.info("celery_analytics_refreshed", extra=result)
    return result