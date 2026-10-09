
from decimal import Decimal
from typing import Any

import structlog
from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from apps.carts.models import Cart, CartItem
from apps.catalog.models import SKU
from apps.orders.models import Order, OrderItem
from apps.users.models import User
from apps.vendors.models import Vendor

from apps.notifications.models import Notification
from apps.notifications.services import notify_user

logger = structlog.get_logger("apps.orders")

ALLOWED_STATUS_TRANSITIONS: dict[str, set[str]] = {
    Order.Status.PENDING: {Order.Status.PAID, Order.Status.CANCELLED},
    Order.Status.PAID: {Order.Status.SHIPPED, Order.Status.CANCELLED},
    Order.Status.SHIPPED: {Order.Status.COMPLETED},
    Order.Status.COMPLETED: set(),
    Order.Status.CANCELLED: set(),
}


class OrderService:

    @staticmethod
    @transaction.atomic
    def create_from_cart(*, user: User, shipping_address: dict[str, Any]) -> Order:
        cart = Cart.objects.select_for_update().filter(user=user).first()
        if cart is None:
            raise ValidationError({"cart": "Корзина пуста."})

        cart_items = list(CartItem.objects.filter(cart=cart).order_by("sku_id"))
        if not cart_items:
            raise ValidationError({"cart": "Корзина пуста."})

        sku_ids = [item.sku_id for item in cart_items]

        locked_skus_list = list(
            SKU.objects.select_for_update()
            .select_related("product", "product__vendor", "product__vendor__owner")
            .filter(id__in=sku_ids)
            .order_by("id")
        )
        locked_skus = {sku.id: sku for sku in locked_skus_list}

        total_amount = Decimal("0.00")
        order_items_to_create: list[OrderItem] = []
        skus_to_update: list[SKU] = []
        vendor_owner_ids: set[int] = set()
        now = timezone.now()

        for cart_item in cart_items:
            sku = locked_skus.get(cart_item.sku_id)
            if sku is None:
                raise ValidationError({"cart": f"SKU #{cart_item.sku_id} больше не существует."})

            if (
                not sku.is_active
                or not sku.product.is_active
                or sku.product.vendor.verification_status != Vendor.VerificationStatus.APPROVED
            ):
                raise ValidationError(
                    {"cart": f"Товар '{sku.product.name}' ({sku.sku_code}) недоступен для покупки."}
                )

            if sku.stock < cart_item.quantity:
                raise ValidationError(
                    {
                        "stock": (
                            f"Недостаточно остатка для '{sku.product.name}' ({sku.sku_code}): "
                            f"запрошено {cart_item.quantity}, доступно {sku.stock}."
                        )
                    }
                )

            sku.stock -= cart_item.quantity
            sku.updated_at = now
            skus_to_update.append(sku)

            unit_price = sku.price
            total_amount += unit_price * cart_item.quantity
            vendor_owner_ids.add(sku.product.vendor.owner_id)

            order_items_to_create.append(
                OrderItem(
                    sku=sku,
                    quantity=cart_item.quantity,
                    unit_price=unit_price,
                    product_name_snapshot=sku.product.name,
                )
            )

        order = Order.objects.create(
            user=user,
            status=Order.Status.PENDING,
            total_amount=total_amount,
            shipping_address=shipping_address,
        )

        for order_item in order_items_to_create:
            order_item.order = order
        OrderItem.objects.bulk_create(order_items_to_create)

        SKU.objects.bulk_update(skus_to_update, ["stock", "updated_at"])

        CartItem.objects.filter(cart=cart).delete()

        logger.info(
            "order_created",
            order_id=order.id,
            user_id=user.id,
            total_amount=str(order.total_amount),
            items_count=len(order_items_to_create),
            vendor_owner_ids=sorted(vendor_owner_ids),
        )

        vendor_notifications: dict[int, dict[str, Any]] = {}
        for item in order_items_to_create:
            vendor = item.sku.product.vendor
            owner_id = vendor.owner_id
            entry = vendor_notifications.setdefault(
                owner_id,
                {
                    "order_id": order.id,
                    "vendor_id": vendor.id,
                    "vendor_name": vendor.name,
                    "items_count": 0,
                    "vendor_subtotal": Decimal("0.00"),
                },
            )
            entry["items_count"] += item.quantity
            entry["vendor_subtotal"] += item.unit_price * item.quantity

        def _dispatch_new_order_notifications() -> None:
            for owner_id, data in vendor_notifications.items():
                notify_user(
                    user_id=owner_id,
                    type=Notification.Type.NEW_ORDER,
                    payload={
                        "order_id": data["order_id"],
                        "vendor_id": data["vendor_id"],
                        "vendor_name": data["vendor_name"],
                        "items_count": data["items_count"],
                        "vendor_subtotal": str(data["vendor_subtotal"]),
                    },
                )

        transaction.on_commit(_dispatch_new_order_notifications)

        return (
            Order.objects.select_related("user")
            .prefetch_related("items__sku", "items__sku__product", "items__sku__product__vendor")
            .get(pk=order.pk)
        )

    @staticmethod
    @transaction.atomic
    def change_status(*, order: Order, new_status: str, actor: User) -> Order:
        locked_order = Order.objects.select_for_update().get(pk=order.pk)
        current_status = locked_order.status

        if new_status == current_status:
            return (
                Order.objects.select_related("user")
                .prefetch_related("items__sku", "items__sku__product", "items__sku__product__vendor")
                .get(pk=locked_order.pk)
            )

        allowed = ALLOWED_STATUS_TRANSITIONS.get(current_status, set())
        if new_status not in allowed:
            raise ValidationError(
                {
                    "status": (
                        f"Недопустимый переход статуса: '{current_status}' -> '{new_status}'."
                    )
                }
            )

        if new_status == Order.Status.CANCELLED:
            items = list(OrderItem.objects.filter(order=locked_order).order_by("sku_id"))
            sku_ids = [item.sku_id for item in items]
            locked_skus = {
                sku.id: sku
                for sku in SKU.objects.select_for_update().filter(id__in=sku_ids).order_by("id")
            }
            now = timezone.now()
            skus_to_restore: list[SKU] = []
            for item in items:
                sku = locked_skus[item.sku_id]
                sku.stock += item.quantity
                sku.updated_at = now
                skus_to_restore.append(sku)
            if skus_to_restore:
                SKU.objects.bulk_update(skus_to_restore, ["stock", "updated_at"])

        locked_order.status = new_status
        locked_order.save(update_fields=["status", "updated_at"])

        logger.info(
            "order_status_changed",
            order_id=locked_order.id,
            previous_status=current_status,
            new_status=new_status,
            actor_id=actor.id,
        )

        order_id = locked_order.id
        purchaser_id = locked_order.user_id

        def _dispatch_order_status_notification() -> None:
            notify_user(
                user_id=purchaser_id,
                type=Notification.Type.ORDER_STATUS,
                payload={
                    "order_id": order_id,
                    "previous_status": current_status,
                    "status": new_status,
                },
            )

        transaction.on_commit(_dispatch_order_status_notification)

        return (
            Order.objects.select_related("user")
            .prefetch_related("items__sku", "items__sku__product", "items__sku__product__vendor")
            .get(pk=locked_order.pk)
        )