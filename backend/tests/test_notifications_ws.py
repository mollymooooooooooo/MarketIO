
from decimal import Decimal

import pytest
from channels.db import database_sync_to_async
from channels.testing import WebsocketCommunicator

from apps.carts.models import Cart, CartItem
from apps.catalog.models import SKU, Category, Product
from apps.notifications.models import Notification
from apps.notifications.services import notify_user
from apps.orders.models import Order
from apps.orders.services import OrderService
from apps.users.models import User
from apps.users.services import AuthService
from apps.vendors.models import Vendor
from apps.vendors.services import VendorService
from config.asgi import application


def _create_order_fixture() -> tuple[User, User, Order]:
    customer = User.objects.create_user(email="ws_buyer@example.com", password="Password123!")
    vendor_user = User.objects.create_user(
        email="ws_vendor@example.com",
        password="Password123!",
        role=User.Role.VENDOR,
    )
    vendor = Vendor.objects.create(
        owner=vendor_user,
        name="WS Test Shop",
        slug="ws-test-shop",
        verification_status=Vendor.VerificationStatus.APPROVED,
    )
    category = Category.objects.create(name="Обувь", slug="ws-shoes")
    product = Product.objects.create(
        name="Ботинки зимние",
        slug="ws-winter-boots",
        category=category,
        vendor=vendor,
        is_active=True,
    )
    sku = SKU.objects.create(
        product=product,
        sku_code="WS-BOOT-42",
        price=Decimal("7500.00"),
        stock=10,
        is_active=True,
    )
    cart = Cart.objects.create(user=customer)
    CartItem.objects.create(cart=cart, sku=sku, quantity=2)

    order = OrderService.create_from_cart(
        user=customer,
        shipping_address={"full_name": "Тест", "phone": "+79000000000", "city": "Москва", "street": "Тверская 1"},
    )
    return customer, vendor_user, order


@pytest.mark.asyncio
@pytest.mark.django_db(transaction=True)
async def test_ws_receives_order_status_change_via_query_token() -> None:
    customer, vendor_user, order = await database_sync_to_async(_create_order_fixture)()
    tokens = await database_sync_to_async(AuthService.build_tokens_for_user)(customer)

    communicator = WebsocketCommunicator(
        application,
        f"/ws/notifications/?token={tokens.access}",
    )
    connected, _ = await communicator.connect()
    assert connected is True

    hello = await communicator.receive_json_from()
    assert hello == {"event": "connected", "user_id": customer.id}

    await database_sync_to_async(OrderService.change_status)(
        order=order,
        new_status=Order.Status.PAID,
        actor=vendor_user,
    )

    message = await communicator.receive_json_from(timeout=3)
    assert message["event"] == "notification"
    notif = message["notification"]
    assert notif["type"] == Notification.Type.ORDER_STATUS
    assert notif["payload"]["order_id"] == order.id
    assert notif["payload"]["previous_status"] == Order.Status.PENDING
    assert notif["payload"]["status"] == Order.Status.PAID
    assert notif["is_read"] is False

    exists = await database_sync_to_async(
        lambda: Notification.objects.filter(
            pk=notif["id"],
            user=customer,
            type=Notification.Type.ORDER_STATUS,
        ).exists()
    )()
    assert exists is True

    await communicator.disconnect()


@pytest.mark.asyncio
@pytest.mark.django_db(transaction=True)
async def test_ws_authenticate_via_first_message_and_vendor_verification() -> None:
    admin = await database_sync_to_async(User.objects.create_superuser)(
        "ws_admin@example.com", "AdminPass123!"
    )
    owner = await database_sync_to_async(User.objects.create_user)(
        email="ws_new_vendor@example.com", password="Password123!"
    )
    vendor = await database_sync_to_async(VendorService.create_vendor)(
        owner=owner,
        name="New WS Store",
    )

    tokens = await database_sync_to_async(AuthService.build_tokens_for_user)(owner)
    communicator = WebsocketCommunicator(application, "/ws/notifications/")
    connected, _ = await communicator.connect()
    assert connected is True

    await communicator.send_json_to({"type": "authenticate", "token": tokens.access})
    auth_reply = await communicator.receive_json_from(timeout=3)
    assert auth_reply == {"event": "authenticated", "user_id": owner.id}

    await database_sync_to_async(VendorService.set_verification_status)(
        vendor=vendor,
        verification_status=Vendor.VerificationStatus.APPROVED,
        moderator=admin,
    )

    message = await communicator.receive_json_from(timeout=3)
    assert message["event"] == "notification"
    assert message["notification"]["type"] == Notification.Type.VENDOR_APPROVED
    assert message["notification"]["payload"]["vendor_id"] == vendor.id

    await communicator.disconnect()


@pytest.mark.asyncio
@pytest.mark.django_db(transaction=True)
async def test_ws_rejects_invalid_jwt_token() -> None:
    communicator = WebsocketCommunicator(
        application,
        "/ws/notifications/?token=invalid.jwt.token",
    )
    connected, close_code = await communicator.connect()
    assert connected is False
    assert close_code == 4001


@pytest.mark.asyncio
@pytest.mark.django_db(transaction=True)
async def test_ws_group_isolation_between_users() -> None:
    user_a = await database_sync_to_async(User.objects.create_user)(
        email="ws_user_a@example.com", password="Password123!"
    )
    user_b = await database_sync_to_async(User.objects.create_user)(
        email="ws_user_b@example.com", password="Password123!"
    )

    tokens_a = await database_sync_to_async(AuthService.build_tokens_for_user)(user_a)
    tokens_b = await database_sync_to_async(AuthService.build_tokens_for_user)(user_b)

    comm_a = WebsocketCommunicator(
        application,
        f"/ws/notifications/?token={tokens_a.access}",
    )
    comm_b = WebsocketCommunicator(
        application,
        f"/ws/notifications/?token={tokens_b.access}",
    )

    assert (await comm_a.connect())[0] is True
    assert (await comm_b.connect())[0] is True
    await comm_a.receive_json_from()
    await comm_b.receive_json_from()

    await database_sync_to_async(notify_user)(
        user_id=user_a.id,
        type=Notification.Type.NEW_ORDER,
        payload={"order_id": 777},
    )

    msg_a = await comm_a.receive_json_from(timeout=3)
    assert msg_a["notification"]["payload"]["order_id"] == 777

    assert await comm_b.receive_nothing(timeout=0.3) is True

    await comm_a.disconnect()
    await comm_b.disconnect()