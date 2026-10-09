
from decimal import Decimal
from unittest.mock import patch

import numpy as np
import pytest

from apps.catalog.models import ProductEmbedding
from apps.catalog.services.embeddings import l2_normalize, upsert_product_embedding
from apps.orders.models import Order, OrderItem
from tests.factories import ProductFactory, SKUFactory


def _deterministic_semantic_vector(text: str) -> list[float]:
    low = text.lower()
    vec = np.zeros(384, dtype=np.float32)

    if any(tok in low for tok in ("куртк", "пуховик", "парк", "аляск", "зимн", "тепл")):
        vec[0] = 1.0
        if "пуховик" in low:
            vec[1] = 0.25
        elif "парк" in low:
            vec[2] = 0.25
        elif "аляск" in low:
            vec[3] = 0.25
        else:
            vec[1] = vec[2] = vec[3] = 0.15
    elif any(tok in low for tok in ("ноутбук", "процессор", "экран", "ultrabook")):
        vec[10] = 1.0
        vec[11] = 0.2
    elif any(tok in low for tok in ("кофеварк", "эспрессо", "чайник")):
        vec[20] = 1.0
        vec[21] = 0.2
    else:
        vec[30] = 1.0

    return l2_normalize(vec)


@pytest.mark.django_db
def test_semantic_search_winter_jacket_finds_synonyms_and_caches_query(
    api_client,
    approved_vendor,
    category_tree,
) -> None:
    _, child_cat = category_tree

    down_jacket = ProductFactory(
        name="Пуховик Arctic",
        slug="puhovik-arctic",
        description="Натуральный гусиный пух для суровых морозов",
        category=child_cat,
        vendor=approved_vendor,
    )
    parka = ProductFactory(
        name="Парка Nord",
        slug="parka-nord",
        description="Удлиненная модель с утепленной подкладкой",
        category=child_cat,
        vendor=approved_vendor,
    )
    alaska = ProductFactory(
        name="Аляска Polar",
        slug="alyaska-polar",
        description="Классический фасон с меховой опушкой",
        category=child_cat,
        vendor=approved_vendor,
    )
    laptop = ProductFactory(
        name="Ноутбук ProBook 16",
        slug="noutbuk-probook-16",
        description="Мощный процессор и матовый экран",
        category=child_cat,
        vendor=approved_vendor,
    )
    coffee = ProductFactory(
        name="Кофеварка Espresso Mini",
        slug="kofevarka-espresso",
        description="Автоматическое приготовление эспрессо",
        category=child_cat,
        vendor=approved_vendor,
    )

    for idx, prod in enumerate((down_jacket, parka, alaska, laptop, coffee), start=1):
        SKUFactory(product=prod, sku_code=f"SEM-{idx}", price=Decimal("10000.00"), stock=5)

    with patch(
        "apps.catalog.services.embeddings.encode_text",
        side_effect=_deterministic_semantic_vector,
    ) as mocked_encode:
        for prod in (down_jacket, parka, alaska, laptop, coffee):
            record = upsert_product_embedding(prod.id)
            assert record is not None
            assert np.isclose(np.linalg.norm(record.embedding), 1.0, atol=1e-4)

        mocked_encode.reset_mock()

        resp = api_client.get("/api/products/search/?q=теплая+зимняя+куртка")
        assert resp.status_code == 200
        payload = resp.json()
        assert payload["mode"] == "semantic"
        assert mocked_encode.call_count == 1

        top3_slugs = {item["slug"] for item in payload["results"][:3]}
        assert top3_slugs == {"puhovik-arctic", "parka-nord", "alyaska-polar"}

        resp_cached = api_client.get("/api/products/search/?q=  Теплая   зимняя куртка ")
        assert resp_cached.status_code == 200
        assert mocked_encode.call_count == 1

    sim_resp = api_client.get(f"/api/products/{down_jacket.slug}/similar/")
    assert sim_resp.status_code == 200
    sim_data = sim_resp.json()
    assert sim_data["mode"] == "semantic"
    sim_slugs = [item["slug"] for item in sim_data["results"]]
    assert down_jacket.slug not in sim_slugs
    assert set(sim_slugs[:2]) == {"parka-nord", "alyaska-polar"}


@pytest.mark.django_db
def test_personalized_recommendations_based_on_order_history(
    auth_client_factory,
    customer,
    approved_vendor,
    category_tree,
) -> None:
    _, child_cat = category_tree
    bought = ProductFactory(name="Пуховик купленный", slug="puhovik-bought", category=child_cat, vendor=approved_vendor)
    candidate_warm = ProductFactory(name="Парка похожая", slug="parka-candidate", category=child_cat, vendor=approved_vendor)
    candidate_tech = ProductFactory(name="Ноутбук чужой", slug="laptop-candidate", category=child_cat, vendor=approved_vendor)

    bought_sku = SKUFactory(product=bought, sku_code="REC-1", price=Decimal("8000.00"), stock=5)
    SKUFactory(product=candidate_warm, sku_code="REC-2", price=Decimal("9000.00"), stock=5)
    SKUFactory(product=candidate_tech, sku_code="REC-3", price=Decimal("60000.00"), stock=5)

    with patch(
        "apps.catalog.services.embeddings.encode_text",
        side_effect=_deterministic_semantic_vector,
    ):
        for prod in (bought, candidate_warm, candidate_tech):
            upsert_product_embedding(prod.id)

    order = Order.objects.create(user=customer, status=Order.Status.PAID, total_amount=Decimal("8000.00"))
    OrderItem.objects.create(
        order=order,
        sku=bought_sku,
        quantity=1,
        unit_price=Decimal("8000.00"),
        product_name_snapshot=bought.name,
    )

    client = auth_client_factory(customer)
    rec_resp = client.get("/api/products/recommended/")
    assert rec_resp.status_code == 200
    rec_data = rec_resp.json()
    assert rec_data["mode"] == "semantic"
    rec_slugs = [item["slug"] for item in rec_data["results"]]
    assert bought.slug not in rec_slugs
    assert rec_slugs[0] == candidate_warm.slug


@pytest.mark.django_db
def test_semantic_search_falls_back_to_fts_when_no_embeddings(
    api_client,
    approved_vendor,
    category_tree,
) -> None:
    _, child_cat = category_tree
    prod = ProductFactory(
        name="Уникальный рюкзак туриста",
        slug="ryukzak-turista",
        description="Вместительный походный рюкзак 60 литров",
        category=child_cat,
        vendor=approved_vendor,
    )
    SKUFactory(product=prod, sku_code="FTS-1", price=Decimal("5500.00"), stock=3)
    assert ProductEmbedding.objects.count() == 0

    resp = api_client.get("/api/products/search/?q=рюкзак")
    assert resp.status_code == 200
    data = resp.json()
    assert data["mode"] == "fts_fallback"
    assert data["count"] == 1
    assert data["results"][0]["slug"] == prod.slug

    assert api_client.get("/api/products/search/?q=").status_code == 400