
from datetime import timedelta
from decimal import Decimal

import pytest
from django.test import override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from apps.analytics.services import AnalyticsService
from apps.carts.models import Cart, CartItem
from apps.catalog.models import SKU, Category, Product
from apps.orders.models import Order, OrderItem
from apps.users.models import User
from apps.users.services import AuthService
from apps.vendors.models import Vendor


def _auth_client(user: User) -> APIClient:
    client = APIClient()
    tokens = AuthService.build_tokens_for_user(user)
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens.access}")
    return client


@pytest.fixture
def analytics_dataset(db):
    category = Category.objects.create(name="Одежда", slug="analytics-clothes")

    user_a = User.objects.create_user(
        email="vendor_a@example.com", password="Password123!", role=User.Role.VENDOR
    )
    vendor_a = Vendor.objects.create(
        owner=user_a,
        name="Shop A",
        slug="shop-a",
        verification_status=Vendor.VerificationStatus.APPROVED,
    )

    user_b = User.objects.create_user(
        email="vendor_b@example.com", password="Password123!", role=User.Role.VENDOR
    )
    vendor_b = Vendor.objects.create(
        owner=user_b,
        name="Shop B",
        slug="shop-b",
        verification_status=Vendor.VerificationStatus.APPROVED,
    )

    buyer = User.objects.create_user(email="analytics_buyer@example.com", password="Password123!")

    prod_a1 = Product.objects.create(name="Парка А", slug="parka-a", category=category, vendor=vendor_a)
    sku_a1 = SKU.objects.create(product=prod_a1, sku_code="A-SKU-1", price=Decimal("1000.00"), stock=50)
    sku_a2 = SKU.objects.create(product=prod_a1, sku_code="A-SKU-2", price=Decimal("500.00"), stock=50)

    prod_b1 = Product.objects.create(name="Куртка Б", slug="kurtka-b", category=category, vendor=vendor_b)
    sku_b1 = SKU.objects.create(product=prod_b1, sku_code="B-SKU-1", price=Decimal("9000.00"), stock=20)

    now = timezone.now()
    two_days_ago = now - timedelta(days=2)

    order_1 = Order.objects.create(user=buyer, status=Order.Status.PAID, total_amount=Decimal("2500.00"))
    Order.objects.filter(pk=order_1.pk).update(created_at=two_days_ago)
    OrderItem.objects.create(
        order=order_1, sku=sku_a1, quantity=2, unit_price=Decimal("1000.00"), product_name_snapshot="Парка А"
    )
    OrderItem.objects.create(
        order=order_1, sku=sku_a2, quantity=1, unit_price=Decimal("500.00"), product_name_snapshot="Парка А"
    )

    order_2 = Order.objects.create(user=buyer, status=Order.Status.COMPLETED, total_amount=Decimal("1000.00"))
    OrderItem.objects.create(
        order=order_2, sku=sku_a1, quantity=1, unit_price=Decimal("1000.00"), product_name_snapshot="Парка А"
    )

    order_3 = Order.objects.create(user=buyer, status=Order.Status.CANCELLED, total_amount=Decimal("500.00"))
    OrderItem.objects.create(
        order=order_3, sku=sku_a2, quantity=1, unit_price=Decimal("500.00"), product_name_snapshot="Парка А"
    )

    cart = Cart.objects.create(user=buyer)
    CartItem.objects.create(cart=cart, sku=sku_a1, quantity=1)

    order_4 = Order.objects.create(user=buyer, status=Order.Status.SHIPPED, total_amount=Decimal("9000.00"))
    OrderItem.objects.create(
        order=order_4, sku=sku_b1, quantity=1, unit_price=Decimal("9000.00"), product_name_snapshot="Куртка Б"
    )

    AnalyticsService.refresh_materialized_views(concurrently=True)

    return {
        "user_a": user_a,
        "vendor_a": vendor_a,
        "user_b": user_b,
        "vendor_b": vendor_b,
        "buyer": buyer,
        "sku_a1": sku_a1,
        "sku_a2": sku_a2,
        "sku_b1": sku_b1,
    }


@pytest.mark.django_db
def test_vendor_analytics_summary_and_isolation(analytics_dataset) -> None:
    client_a = _auth_client(analytics_dataset["user_a"])
    client_b = _auth_client(analytics_dataset["user_b"])
    client_buyer = _auth_client(analytics_dataset["buyer"])

    assert client_buyer.get("/api/vendor/analytics/summary/").status_code == 403

    resp_a = client_a.get("/api/vendor/analytics/summary/")
    assert resp_a.status_code == 200
    data_a = resp_a.json()
    assert data_a["vendor_id"] == analytics_dataset["vendor_a"].id
    assert Decimal(data_a["total_revenue"]) == Decimal("3500.00")
    assert data_a["total_orders"] == 2
    assert Decimal(data_a["avg_order_value"]) == Decimal("1750.00")
    assert Decimal(data_a["conversion_rate"]) == Decimal("50.00")

    resp_b = client_b.get("/api/vendor/analytics/summary/")
    assert resp_b.status_code == 200
    data_b = resp_b.json()
    assert data_b["vendor_id"] == analytics_dataset["vendor_b"].id
    assert Decimal(data_b["total_revenue"]) == Decimal("9000.00")
    assert data_b["total_orders"] == 1
    assert Decimal(data_b["avg_order_value"]) == Decimal("9000.00")
    assert Decimal(data_b["conversion_rate"]) == Decimal("100.00")


@pytest.mark.django_db
def test_vendor_top_skus_sales_and_timeseries(analytics_dataset) -> None:
    client_a = _auth_client(analytics_dataset["user_a"])

    top_resp = client_a.get("/api/vendor/analytics/top-skus/?limit=10")
    assert top_resp.status_code == 200
    top_skus = top_resp.json()
    assert len(top_skus) == 2
    assert top_skus[0]["sku_code"] == "A-SKU-1"
    assert top_skus[0]["rank"] == 1
    assert top_skus[0]["units_sold"] == 3
    assert Decimal(top_skus[0]["revenue"]) == Decimal("3000.00")
    assert top_skus[1]["sku_code"] == "A-SKU-2"
    assert top_skus[1]["rank"] == 2

    sales_day = client_a.get("/api/vendor/analytics/sales/?granularity=day")
    assert sales_day.status_code == 200
    assert len(sales_day.json()["results"]) == 2

    sales_month = client_a.get("/api/vendor/analytics/sales/?granularity=month")
    assert sales_month.status_code == 200
    total_rev_month = sum(Decimal(r["revenue"]) for r in sales_month.json()["results"])
    assert total_rev_month == Decimal("3500.00")

    ts_resp = client_a.get("/api/vendor/analytics/timeseries/?metric=units&period=7d")
    assert ts_resp.status_code == 200
    ts_data = ts_resp.json()
    assert ts_data["metric"] == "units"
    assert len(ts_data["points"]) == 7
    total_units = sum(int(Decimal(p["value"])) for p in ts_data["points"])
    assert total_units == 4


@pytest.mark.django_db
def test_manual_analytics_refresh_endpoint_and_throttling(analytics_dataset) -> None:
    client_a = _auth_client(analytics_dataset["user_a"])

    with override_settings(
        REST_FRAMEWORK={
            **__import__("django.conf").conf.settings.REST_FRAMEWORK,
            "DEFAULT_THROTTLE_RATES": {
                "anon": "60/min",
                "user": "300/min",
                "search": "30/min",
                "analytics_refresh": "1/min",
            },
        }
    ):
        first = client_a.post("/api/vendor/analytics/refresh/")
        assert first.status_code == 202
        assert first.json()["status"] == "queued"

        second = client_a.post("/api/vendor/analytics/refresh/")
        assert second.status_code == 429