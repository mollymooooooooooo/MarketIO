
from __future__ import annotations

import hashlib
import threading
from typing import TYPE_CHECKING

import numpy as np
import structlog
from django.conf import settings
from django.core.cache import cache
from django.db.models import QuerySet
from pgvector.django import CosineDistance

from apps.catalog.models import Product, ProductEmbedding
from apps.catalog.services.search import apply_fulltext_search

if TYPE_CHECKING:
    from sentence_transformers import SentenceTransformer

    from apps.users.models import User

logger = structlog.get_logger("apps.catalog.embeddings")

QUERY_EMBEDDING_CACHE_TTL = 3600

_model_lock = threading.Lock()
_model_instance: SentenceTransformer | None = None


def get_embedding_model() -> SentenceTransformer:
    global _model_instance
    if _model_instance is None:
        with _model_lock:
            if _model_instance is None:
                from sentence_transformers import SentenceTransformer

                model_name = settings.EMBEDDING_MODEL_NAME
                logger.info("embedding_model_loading", model_name=model_name)
                _model_instance = SentenceTransformer(model_name, device="cpu")
                logger.info("embedding_model_loaded", model_name=model_name)
    return _model_instance


def l2_normalize(vector: np.ndarray) -> list[float]:
    arr = np.asarray(vector, dtype=np.float32)
    norm = float(np.linalg.norm(arr))
    if norm > 0.0:
        arr = arr / norm
    return arr.tolist()


def build_product_embedding_text(product: Product) -> str:
    parts: list[str] = [product.name.strip()]

    if product.description:
        parts.append(product.description.strip())

    if product.category_id:
        parts.append(f"Категория: {product.category.get_full_path()}")

    attr_labels: list[str] = []
    seen: set[str] = set()
    for sku in product.skus.all():
        for attr_val in sku.attributes.all():
            label = f"{attr_val.attribute.name}: {attr_val.value}"
            if label not in seen:
                seen.add(label)
                attr_labels.append(label)
    if attr_labels:
        parts.append("Характеристики: " + ", ".join(attr_labels))

    return ". ".join(part for part in parts if part)


def encode_text(text: str) -> list[float]:
    model = get_embedding_model()
    raw_vector = model.encode(
        text,
        convert_to_numpy=True,
        normalize_embeddings=True,
        show_progress_bar=False,
    )
    return l2_normalize(raw_vector)


def generate_product_embedding(product: Product) -> list[float]:
    document = build_product_embedding_text(product)
    return encode_text(document)


def upsert_product_embedding(product_id: int) -> ProductEmbedding | None:
    product = (
        Product.objects.select_related("category", "category__parent")
        .prefetch_related("skus__attributes__attribute")
        .filter(pk=product_id)
        .first()
    )
    if product is None:
        logger.warning("embedding_product_not_found", product_id=product_id)
        return None

    vector = generate_product_embedding(product)
    record, created = ProductEmbedding.objects.update_or_create(
        product=product,
        defaults={"embedding": vector},
    )
    logger.info(
        "product_embedding_upserted",
        product_id=product.id,
        created=created,
        dimensions=len(vector),
    )
    return record


def get_query_embedding(query_text: str) -> list[float]:
    normalized_query = " ".join(query_text.strip().lower().split())
    digest = hashlib.sha256(normalized_query.encode("utf-8")).hexdigest()
    cache_key = f"search:query_embedding:v1:{digest}"

    cached_vector = cache.get(cache_key)
    if cached_vector is not None:
        return cached_vector

    vector = encode_text(normalized_query)
    cache.set(cache_key, vector, timeout=QUERY_EMBEDDING_CACHE_TTL)
    return vector


def semantic_search_products(
    *,
    base_qs: QuerySet[Product],
    query_text: str,
    limit: int = 20,
) -> tuple[list[Product], str]:
    clean_query = query_text.strip()
    if not clean_query:
        return [], "semantic"

    has_embeddings = base_qs.filter(product_embedding__isnull=False).exists()
    if not has_embeddings:
        logger.info("semantic_search_fallback_no_embeddings", query=clean_query)
        fts_results = list(apply_fulltext_search(base_qs, clean_query)[:limit])
        return fts_results, "fts_fallback"

    try:
        query_vector = get_query_embedding(clean_query)
    except Exception as exc:
        logger.error("semantic_search_encode_failed", query=clean_query, error=str(exc))
        fts_results = list(apply_fulltext_search(base_qs, clean_query)[:limit])
        return fts_results, "fts_fallback"

    results = list(
        base_qs.filter(product_embedding__isnull=False)
        .annotate(distance=CosineDistance("product_embedding__embedding", query_vector))
        .order_by("distance")[:limit]
    )

    if not results:
        fts_results = list(apply_fulltext_search(base_qs, clean_query)[:limit])
        return fts_results, "fts_fallback"

    return results, "semantic"


def get_similar_products(
    *,
    base_qs: QuerySet[Product],
    product: Product,
    limit: int = 8,
) -> tuple[list[Product], str]:
    embedding_record = getattr(product, "product_embedding", None)
    if embedding_record is None:
        fallback = list(
            base_qs.filter(category_id=product.category_id)
            .exclude(pk=product.pk)
            .order_by("-avg_rating", "-created_at")[:limit]
        )
        return fallback, "category_fallback"

    results = list(
        base_qs.filter(product_embedding__isnull=False)
        .exclude(pk=product.pk)
        .annotate(
            distance=CosineDistance(
                "product_embedding__embedding",
                embedding_record.embedding,
            )
        )
        .order_by("distance")[:limit]
    )
    if not results:
        fallback = list(
            base_qs.filter(category_id=product.category_id)
            .exclude(pk=product.pk)
            .order_by("-avg_rating", "-created_at")[:limit]
        )
        return fallback, "category_fallback"

    return results, "semantic"


def get_recommended_products(
    *,
    base_qs: QuerySet[Product],
    user: User,
    limit: int = 20,
) -> tuple[list[Product], str]:
    from apps.orders.models import Order, OrderItem

    purchased_product_ids = list(
        OrderItem.objects.filter(order__user=user)
        .exclude(order__status=Order.Status.CANCELLED)
        .values_list("sku__product_id", flat=True)
        .distinct()
    )

    if not purchased_product_ids:
        popular = list(base_qs.order_by("-avg_rating", "-created_at")[:limit])
        return popular, "popular_fallback"

    purchased_vectors = list(
        ProductEmbedding.objects.filter(product_id__in=purchased_product_ids).values_list(
            "embedding", flat=True
        )
    )
    if not purchased_vectors:
        popular = list(
            base_qs.exclude(id__in=purchased_product_ids)
            .order_by("-avg_rating", "-created_at")[:limit]
        )
        return popular, "popular_fallback"

    mean_vector = np.mean(np.asarray(purchased_vectors, dtype=np.float32), axis=0)
    user_profile_vector = l2_normalize(mean_vector)

    results = list(
        base_qs.filter(product_embedding__isnull=False)
        .exclude(id__in=purchased_product_ids)
        .annotate(distance=CosineDistance("product_embedding__embedding", user_profile_vector))
        .order_by("distance")[:limit]
    )
    if not results:
        popular = list(
            base_qs.exclude(id__in=purchased_product_ids)
            .order_by("-avg_rating", "-created_at")[:limit]
        )
        return popular, "popular_fallback"

    return results, "semantic"