
import pytest

from apps.users.models import User
from apps.vendors.models import Vendor


@pytest.mark.django_db
def test_vendor_lifecycle_and_permissions(
    api_client,
    auth_client_factory,
    customer,
    approved_vendor,
    admin_user,
) -> None:
    buyer_client = auth_client_factory(customer)
    other_vendor_client = auth_client_factory(approved_vendor.owner)
    admin_client = auth_client_factory(admin_user)

    create_resp = buyer_client.post(
        "/api/vendors/",
        {"name": "Сибирский Пух", "description": "Теплая верхняя одежда"},
        format="json",
    )
    assert create_resp.status_code == 201
    slug = create_resp.json()["slug"]
    assert slug == "sibirskiy-puh"
    assert create_resp.json()["verification_status"] == Vendor.VerificationStatus.PENDING

    customer.refresh_from_db()
    assert customer.role == User.Role.VENDOR

    public_list = api_client.get("/api/vendors/").json()["results"]
    assert all(v["slug"] != slug for v in public_list)

    me_resp = buyer_client.get("/api/vendors/me/")
    assert me_resp.status_code == 200
    assert me_resp.json()["slug"] == slug

    foreign_patch = other_vendor_client.patch(
        f"/api/vendors/{slug}/",
        {"description": "Взлом"},
        format="json",
    )
    assert foreign_patch.status_code in (403, 404)

    self_verify = buyer_client.patch(
        f"/api/vendors/{slug}/verify/",
        {"verification_status": "approved"},
        format="json",
    )
    assert self_verify.status_code == 403

    approve_resp = admin_client.patch(
        f"/api/vendors/{slug}/verify/",
        {"verification_status": "approved"},
        format="json",
    )
    assert approve_resp.status_code == 200
    assert approve_resp.json()["verification_status"] == Vendor.VerificationStatus.APPROVED

    public_after = api_client.get("/api/vendors/").json()["results"]
    assert any(v["slug"] == slug for v in public_after)

    own_patch = buyer_client.patch(
        f"/api/vendors/{slug}/",
        {"description": "Обновленное описание"},
        format="json",
    )
    assert own_patch.status_code == 200
    assert own_patch.json()["description"] == "Обновленное описание"

    del_resp = buyer_client.delete(f"/api/vendors/{slug}/")
    assert del_resp.status_code == 204
    customer.refresh_from_db()
    assert customer.role == User.Role.CUSTOMER