
from decimal import Decimal

import pytest
from django.contrib import admin
from django.test import Client, RequestFactory

from apps.catalog.admin import ProductAdmin
from apps.catalog.models import Product
from apps.orders.admin import OrderAdmin, OrderAdminForm
from apps.orders.models import Order
from apps.users.models import User
from apps.vendors.admin import VendorAdmin
from apps.vendors.models import Vendor
from tests.factories import OrderFactory, OrderItemFactory, UserFactory, VendorFactory


@pytest.mark.django_db
def test_health_check_endpoint(api_client) -> None:
    resp = api_client.get("/api/health/")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "ok"
    assert data["components"]["database"] == "ok"
    assert data["components"]["pgvector"] == "enabled"
    assert data["components"]["redis"] == "ok"


@pytest.mark.django_db
def test_admin_site_blocks_vendor_and_allows_admin(admin_user) -> None:
    rf = RequestFactory()
    request = rf.get("/admin/")

    request.user = admin_user
    assert admin.site.has_permission(request) is True

    staff_vendor = UserFactory(role=User.Role.VENDOR, is_staff=True)
    request.user = staff_vendor
    assert admin.site.has_permission(request) is False

    django_client = Client()
    django_client.force_login(admin_user)
    assert django_client.get("/admin/").status_code == 200


@pytest.mark.django_db
def test_product_admin_sku_count_and_order_admin_readonly(
    admin_user,
    product_with_skus,
    customer,
) -> None:
    product, skus = product_with_skus
    rf = RequestFactory()
    request = rf.get("/admin/catalog/product/")
    request.user = admin_user

    prod_admin = ProductAdmin(Product, admin.site)
    qs = prod_admin.get_queryset(request)
    annotated_product = qs.get(pk=product.pk)
    assert prod_admin.sku_count(annotated_product) == 2

    order_admin = OrderAdmin(Order, admin.site)
    assert "total_amount" in order_admin.readonly_fields
    assert order_admin.has_add_permission(request) is False

    order = OrderFactory(user=customer, status=Order.Status.PENDING, total_amount=Decimal("12000.00"))
    OrderItemFactory(order=order, sku=skus[0], quantity=1, unit_price=Decimal("12000.00"))

    invalid_form = OrderAdminForm(data={"status": Order.Status.COMPLETED}, instance=order)
    assert invalid_form.is_valid() is False
    assert "status" in invalid_form.errors

    valid_form = OrderAdminForm(data={"status": Order.Status.PAID}, instance=order)
    assert valid_form.is_valid() is True


@pytest.mark.django_db
def test_vendor_admin_approve_and_reject_actions(admin_user) -> None:
    pending_v1 = VendorFactory(verification_status=Vendor.VerificationStatus.PENDING)
    pending_v2 = VendorFactory(verification_status=Vendor.VerificationStatus.PENDING)

    django_client = Client()
    django_client.force_login(admin_user)

    resp_approve = django_client.post(
        "/admin/vendors/vendor/",
        {
            "action": "approve_vendors",
            "_selected_action": [str(pending_v1.id)],
        },
        follow=True,
    )
    assert resp_approve.status_code == 200
    pending_v1.refresh_from_db()
    assert pending_v1.verification_status == Vendor.VerificationStatus.APPROVED

    resp_reject = django_client.post(
        "/admin/vendors/vendor/",
        {
            "action": "reject_vendors",
            "_selected_action": [str(pending_v2.id)],
        },
        follow=True,
    )
    assert resp_reject.status_code == 200
    pending_v2.refresh_from_db()
    assert pending_v2.verification_status == Vendor.VerificationStatus.REJECTED

    assert "approve_vendors" in VendorAdmin.actions
    assert "reject_vendors" in VendorAdmin.actions