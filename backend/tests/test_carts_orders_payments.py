
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
import threading

import pytest
from django.db import connections
from rest_framework.exceptions import ValidationError

from apps.carts.models import Cart, CartItem
from apps.orders.models import Order
from apps.orders.services import OrderService
from apps.payments.models import Payment
from tests.factories import ProductFactory, SKUFactory, UserFactory


SHIPPING_PAYLOAD = {
    "full_name": "Мария Соколова",
    "phone": "+79995554433",
    "city": "Санкт-Петербург",
    "street": "Невский пр., д. 20",
    "postal_code": "191186",
}


@pytest.mark.django_db
def test_anonymous_and_authenticated_cart_stock_validation(
    api_client,
    auth_client_factory,
    customer,
    product_with_skus,
) -> None:
    _, skus = product_with_skus
    sku = skus[1]

    assert api_client.get("/api/cart/").json()["items"] == []
    anon_add = api_client.post("/api/cart/items/", {"sku_id": sku.id, "quantity": 2}, format="json")
    assert anon_add.status_code == 201
    assert anon_add.json()["total_items"] == 2

    over_stock = api_client.post("/api/cart/items/", {"sku_id": sku.id, "quantity": 1}, format="json")
    assert over_stock.status_code == 400

    buyer_client = auth_client_factory(customer)
    add_resp = buyer_client.post("/api/cart/items/", {"sku_id": sku.id, "quantity": 1}, format="json")
    assert add_resp.status_code == 201
    item_id = add_resp.json()["items"][0]["id"]

    patch_ok = buyer_client.patch(f"/api/cart/items/{item_id}/", {"quantity": 2}, format="json")
    assert patch_ok.status_code == 200
    assert patch_ok.json()["total_items"] == 2

    patch_fail = buyer_client.patch(f"/api/cart/items/{item_id}/", {"quantity": 5}, format="json")
    assert patch_fail.status_code == 400

    del_resp = buyer_client.delete(f"/api/cart/items/{item_id}/")
    assert del_resp.status_code == 200
    assert del_resp.json()["items"] == []


@pytest.mark.django_db
def test_order_snapshots_vendor_isolation_payments_and_cancellation(
    auth_client_factory,
    customer,
    approved_vendor,
    other_vendor,
    category_tree,
) -> None:
    _, child_cat = category_tree
    prod_a = ProductFactory(name="Исходное название А", category=child_cat, vendor=approved_vendor)
    sku_a = SKUFactory(product=prod_a, sku_code="SNAP-A", price=Decimal("1000.00"), stock=5)

    prod_b = ProductFactory(name="Товар другого продавца Б", category=child_cat, vendor=other_vendor)
    sku_b = SKUFactory(product=prod_b, sku_code="SNAP-B", price=Decimal("3000.00"), stock=5)

    buyer_client = auth_client_factory(customer)
    vendor_a_client = auth_client_factory(approved_vendor.owner)
    vendor_b_client = auth_client_factory(other_vendor.owner)

    assert buyer_client.post("/api/cart/items/", {"sku_id": sku_a.id, "quantity": 2}, format="json").status_code == 201
    assert buyer_client.post("/api/cart/items/", {"sku_id": sku_b.id, "quantity": 1}, format="json").status_code == 201

    order_resp = buyer_client.post(
        "/api/orders/",
        {"shipping_address": SHIPPING_PAYLOAD},
        format="json",
    )
    assert order_resp.status_code == 201
    order_id = order_resp.json()["id"]
    assert Decimal(order_resp.json()["total_amount"]) == Decimal("5000.00")

    sku_a.refresh_from_db()
    sku_b.refresh_from_db()
    assert sku_a.stock == 3
    assert sku_b.stock == 4
    assert buyer_client.get("/api/cart/").json()["items"] == []

    prod_a.name = "Новое название А"
    prod_a.save(update_fields=["name"])
    sku_a.price = Decimal("9999.00")
    sku_a.save(update_fields=["price"])

    fetched = buyer_client.get(f"/api/orders/{order_id}/").json()
    item_a = next(i for i in fetched["items"] if i["sku_code"] == "SNAP-A")
    assert item_a["product_name_snapshot"] == "Исходное название А"
    assert Decimal(item_a["unit_price"]) == Decimal("1000.00")

    vendor_a_orders = vendor_a_client.get("/api/orders/").json()["results"]
    assert len(vendor_a_orders) == 1
    assert [i["sku_code"] for i in vendor_a_orders[0]["items"]] == ["SNAP-A"]

    vendor_b_orders = vendor_b_client.get("/api/orders/").json()["results"]
    assert [i["sku_code"] for i in vendor_b_orders[0]["items"]] == ["SNAP-B"]

    fail_pay = buyer_client.post(
        "/api/payments/",
        {"order_id": order_id, "simulate_failure": True},
        format="json",
    )
    assert fail_pay.status_code == 201
    assert fail_pay.json()["status"] == Payment.Status.FAILED

    ok_pay = buyer_client.post("/api/payments/", {"order_id": order_id}, format="json")
    assert ok_pay.status_code == 201
    assert ok_pay.json()["status"] == Payment.Status.SUCCEEDED
    assert Order.objects.get(pk=order_id).status == Order.Status.PAID

    assert buyer_client.patch(
        f"/api/orders/{order_id}/status/",
        {"status": Order.Status.CANCELLED},
        format="json",
    ).status_code == 403

    cancel_resp = vendor_a_client.patch(
        f"/api/orders/{order_id}/status/",
        {"status": Order.Status.CANCELLED},
        format="json",
    )
    assert cancel_resp.status_code == 200
    sku_a.refresh_from_db()
    sku_b.refresh_from_db()
    assert sku_a.stock == 5
    assert sku_b.stock == 5


@pytest.mark.django_db(transaction=True)
def test_order_creation_race_condition_protected_by_select_for_update(
    approved_vendor,
    category_tree,
) -> None:
    _, child_cat = category_tree
    product = ProductFactory(name="Лимитированная куртка", category=child_cat, vendor=approved_vendor)
    scarce_sku = SKUFactory(product=product, sku_code="RARE-1", price=Decimal("20000.00"), stock=1)

    buyer_1 = UserFactory(email="racer1@test.local")
    buyer_2 = UserFactory(email="racer2@test.local")
    for buyer in (buyer_1, buyer_2):
        cart = Cart.objects.create(user=buyer)
        CartItem.objects.create(cart=cart, sku=scarce_sku, quantity=1)

    barrier = threading.Barrier(2)

    def _checkout(buyer):
        try:
            barrier.wait(timeout=5)
            order = OrderService.create_from_cart(user=buyer, shipping_address=SHIPPING_PAYLOAD)
            return ("ok", order.id)
        except ValidationError as exc:
            return ("error", str(exc))
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(_checkout, [buyer_1, buyer_2]))

    outcomes = sorted(r[0] for r in results)
    assert outcomes == ["error", "ok"]

    scarce_sku.refresh_from_db()
    assert scarce_sku.stock == 0
    assert Order.objects.count() == 1