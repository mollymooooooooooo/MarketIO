
from collections.abc import Callable
from unittest.mock import patch

import pytest
from django.core.cache import cache
from rest_framework.test import APIClient

from apps.users.models import User
from apps.users.services import AuthService
from apps.vendors.models import Vendor
from tests.factories import (
    CategoryFactory,
    ProductFactory,
    SKUFactory,
    UserFactory,
    VendorFactory,
)


@pytest.fixture(autouse=True)
def clear_cache_between_tests() -> None:
    cache.clear()
    yield
    cache.clear()


@pytest.fixture(autouse=True)
def mute_embedding_signal_delay(request):
    if request.node.get_closest_marker("allow_embedding_task"):
        yield
        return

    with patch("apps.catalog.signals.update_product_embedding.delay"):
        yield


@pytest.fixture
def api_client() -> APIClient:
    return APIClient()


@pytest.fixture
def auth_client_factory() -> Callable[[User], APIClient]:

    def _make_client(user: User) -> APIClient:
        client = APIClient()
        tokens = AuthService.build_tokens_for_user(user)
        client.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens.access}")
        return client

    return _make_client


@pytest.fixture
def customer(db) -> User:
    return UserFactory(email="customer@test.local", role=User.Role.CUSTOMER)


@pytest.fixture
def admin_user(db) -> User:
    return User.objects.create_superuser("admin@test.local", "AdminPass123!")


@pytest.fixture
def approved_vendor(db) -> Vendor:
    return VendorFactory(
        name="Nordic Gear",
        slug="nordic-gear",
        verification_status=Vendor.VerificationStatus.APPROVED,
    )


@pytest.fixture
def other_vendor(db) -> Vendor:
    return VendorFactory(
        name="Urban Style",
        slug="urban-style",
        verification_status=Vendor.VerificationStatus.APPROVED,
    )


@pytest.fixture
def category_tree(db):
    root = CategoryFactory(name="Одежда", slug="clothes")
    child = CategoryFactory(name="Верхняя одежда", slug="outerwear", parent=root)
    return root, child


@pytest.fixture
def product_with_skus(approved_vendor, category_tree):
    _, child_cat = category_tree
    product = ProductFactory(
        name="Парка полярная",
        slug="parka-polyarnaya",
        category=child_cat,
        vendor=approved_vendor,
    )
    sku_m = SKUFactory(product=product, sku_code="PRK-M", price="12000.00", stock=5)
    sku_l = SKUFactory(product=product, sku_code="PRK-L", price="13500.00", stock=2)
    return product, [sku_m, sku_l]