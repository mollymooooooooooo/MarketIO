
import pytest

from apps.users.models import User


@pytest.mark.django_db
def test_register_login_me_and_logout_blacklist(api_client) -> None:
    reg_resp = api_client.post(
        "/api/auth/register/",
        {
            "email": "NewBuyer@Example.com",
            "password": "StrongPassword123!",
            "password_confirm": "StrongPassword123!",
            "first_name": "Алексей",
            "role": "admin",
        },
        format="json",
    )
    assert reg_resp.status_code == 201
    reg_data = reg_resp.json()
    assert reg_data["user"]["email"] == "newbuyer@example.com"
    assert reg_data["user"]["role"] == User.Role.CUSTOMER
    access = reg_data["access"]
    refresh = reg_data["refresh"]

    assert api_client.get("/api/auth/me/").status_code == 401

    api_client.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")
    me_resp = api_client.get("/api/auth/me/")
    assert me_resp.status_code == 200
    assert me_resp.json()["first_name"] == "Алексей"

    patch_resp = api_client.patch(
        "/api/auth/me/",
        {"last_name": "Смирнов", "role": "admin"},
        format="json",
    )
    assert patch_resp.status_code == 200
    assert patch_resp.json()["last_name"] == "Смирнов"
    assert patch_resp.json()["role"] == User.Role.CUSTOMER

    refresh_resp = api_client.post("/api/auth/refresh/", {"refresh": refresh}, format="json")
    assert refresh_resp.status_code == 200
    new_refresh = refresh_resp.json()["refresh"]

    reuse_old = api_client.post("/api/auth/refresh/", {"refresh": refresh}, format="json")
    assert reuse_old.status_code == 401

    logout_resp = api_client.post("/api/auth/logout/", {"refresh": new_refresh}, format="json")
    assert logout_resp.status_code == 204

    after_logout = api_client.post("/api/auth/refresh/", {"refresh": new_refresh}, format="json")
    assert after_logout.status_code == 401


@pytest.mark.django_db
def test_register_validation_errors(api_client, customer) -> None:
    resp = api_client.post(
        "/api/auth/register/",
        {
            "email": "mismatch@example.com",
            "password": "StrongPassword123!",
            "password_confirm": "DifferentPass123!",
        },
        format="json",
    )
    assert resp.status_code == 400

    dup = api_client.post(
        "/api/auth/register/",
        {
            "email": customer.email.upper(),
            "password": "StrongPassword123!",
            "password_confirm": "StrongPassword123!",
        },
        format="json",
    )
    assert dup.status_code == 400


@pytest.mark.django_db
def test_login_case_insensitive_email(api_client, customer) -> None:
    resp = api_client.post(
        "/api/auth/login/",
        {"email": customer.email.upper(), "password": "StrongPass123!"},
        format="json",
    )
    assert resp.status_code == 200
    assert "access" in resp.json()
    assert resp.json()["user"]["email"] == customer.email