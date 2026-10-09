
import pytest

from apps.notifications.models import Notification
from tests.factories import NotificationFactory, UserFactory


@pytest.mark.django_db
def test_notifications_rest_history_and_mark_read(auth_client_factory, customer) -> None:
    other_user = UserFactory(email="other_notif@test.local")

    n1 = NotificationFactory(user=customer, is_read=False)
    n2 = NotificationFactory(user=customer, is_read=False)
    foreign_n = NotificationFactory(user=other_user, is_read=False)

    client = auth_client_factory(customer)

    list_resp = client.get("/api/notifications/")
    assert list_resp.status_code == 200
    assert list_resp.json()["count"] == 2

    unread_resp = client.get("/api/notifications/unread-count/")
    assert unread_resp.status_code == 200
    assert unread_resp.json()["unread_count"] == 2

    assert client.post(f"/api/notifications/{foreign_n.id}/read/").status_code == 404

    read_one = client.post(f"/api/notifications/{n1.id}/read/")
    assert read_one.status_code == 200
    assert read_one.json()["is_read"] is True
    assert client.get("/api/notifications/unread-count/").json()["unread_count"] == 1

    read_all = client.post("/api/notifications/read-all/")
    assert read_all.status_code == 200
    assert read_all.json()["updated_count"] == 1
    assert Notification.objects.filter(pk=n2.id, is_read=True).exists()
    assert Notification.objects.filter(pk=foreign_n.id, is_read=False).exists()