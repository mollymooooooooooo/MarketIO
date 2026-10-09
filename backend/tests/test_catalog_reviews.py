
from decimal import Decimal

import pytest

from apps.catalog.models import SKU
from apps.vendors.models import Vendor
from tests.factories import (
    ProductAttributeFactory,
    ProductAttributeValueFactory,
    VendorFactory,
)


@pytest.mark.django_db
def test_product_crud_skus_and_owner_isolation(
    api_client,
    auth_client_factory,
    approved_vendor,
    other_vendor,
    category_tree,
) -> None:
    root_cat, child_cat = category_tree
    vendor_client = auth_client_factory(approved_vendor.owner)
    other_client = auth_client_factory(other_vendor.owner)

    color = ProductAttributeFactory(name="Цвет", slug="color")
    black = ProductAttributeValueFactory(attribute=color, value="Черный")

    create_resp = vendor_client.post(
        "/api/products/",
        {
            "name": "Аляска Extreme",
            "description": "Зимняя ветрозащитная куртка с капюшоном",
            "category_id": child_cat.id,
            "skus": [
                {
                    "sku_code": "ALY-BLK-M",
                    "price": "15000.00",
                    "stock": 4,
                    "attribute_value_ids": [black.id],
                },
                {
                    "sku_code": "ALY-BLK-L",
                    "price": "16500.00",
                    "stock": 3,
                    "attribute_value_ids": [black.id],
                },
            ],
        },
        format="json",
    )
    assert create_resp.status_code == 201
    prod_data = create_resp.json()
    slug = prod_data["slug"]
    assert len(prod_data["skus"]) == 2
    assert Decimal(prod_data["min_price"]) == Decimal("15000.00")
    assert prod_data["total_stock"] == 7

    filtered = api_client.get(
        f"/api/products/?category={root_cat.slug}&price_min=14000&price_max=16000&in_stock=true&q=ветрозащитная"
    )
    assert filtered.status_code == 200
    assert filtered.json()["count"] == 1

    tree_resp = api_client.get("/api/categories/?tree=true")
    assert tree_resp.status_code == 200
    assert tree_resp.json()[0]["children"][0]["slug"] == child_cat.slug
    assert api_client.get("/api/attributes/").status_code == 200

    assert other_client.patch(f"/api/products/{slug}/", {"name": "Подмена"}, format="json").status_code == 403
    first_sku_id = prod_data["skus"][0]["id"]
    assert other_client.delete(f"/api/products/{slug}/skus/{first_sku_id}/").status_code == 403

    add_sku = vendor_client.post(
        f"/api/products/{slug}/skus/",
        {"sku_code": "ALY-BLK-XL", "price": "17000.00", "stock": 2},
        format="json",
    )
    assert add_sku.status_code == 201
    new_sku_id = add_sku.json()["id"]

    upd_sku = vendor_client.patch(
        f"/api/products/{slug}/skus/{new_sku_id}/",
        {"stock": 9},
        format="json",
    )
    assert upd_sku.status_code == 200
    assert SKU.objects.get(pk=new_sku_id).stock == 9

    assert vendor_client.delete(f"/api/products/{slug}/skus/{new_sku_id}/").status_code == 204


@pytest.mark.django_db
def test_unapproved_vendor_cannot_create_product(auth_client_factory, category_tree) -> None:
    _, child_cat = category_tree
    pending_vendor = VendorFactory(verification_status=Vendor.VerificationStatus.PENDING)
    client = auth_client_factory(pending_vendor.owner)

    resp = client.post(
        "/api/products/",
        {"name": "Черновик", "category_id": child_cat.id, "skus": []},
        format="json",
    )
    assert resp.status_code == 403


@pytest.mark.django_db
def test_reviews_uniqueness_and_rating_aggregation(
    api_client,
    auth_client_factory,
    customer,
    product_with_skus,
    approved_vendor,
) -> None:
    product, _ = product_with_skus
    buyer_client = auth_client_factory(customer)
    vendor_client = auth_client_factory(approved_vendor.owner)

    self_review = vendor_client.post(
        f"/api/products/{product.slug}/reviews/",
        {"rating": 5, "text": "Сам себя похвалю"},
        format="json",
    )
    assert self_review.status_code == 400

    rev_resp = buyer_client.post(
        f"/api/products/{product.slug}/reviews/",
        {"rating": 4, "text": "Теплая и удобная"},
        format="json",
    )
    assert rev_resp.status_code == 201
    review_id = rev_resp.json()["id"]

    dup_rev = buyer_client.post(
        f"/api/products/{product.slug}/reviews/",
        {"rating": 5, "text": "Второй раз"},
        format="json",
    )
    assert dup_rev.status_code == 400

    prod_detail = api_client.get(f"/api/products/{product.slug}/").json()
    assert prod_detail["avg_rating"] == 4.0
    assert prod_detail["reviews_count"] == 1
    approved_vendor.refresh_from_db()
    assert approved_vendor.rating == Decimal("4.00")

    upd = buyer_client.patch(f"/api/reviews/{review_id}/", {"rating": 5}, format="json")
    assert upd.status_code == 200
    approved_vendor.refresh_from_db()
    assert approved_vendor.rating == Decimal("5.00")

    assert buyer_client.delete(f"/api/reviews/{review_id}/").status_code == 204
    approved_vendor.refresh_from_db()
    assert approved_vendor.rating == Decimal("0.00")