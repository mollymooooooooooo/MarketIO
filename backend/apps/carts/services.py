
from decimal import Decimal
from typing import Any

import structlog
from django.db import transaction
from django.db.models import Prefetch
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.request import Request

from apps.carts.models import Cart, CartItem
from apps.catalog.models import SKU
from apps.vendors.models import Vendor

logger = structlog.get_logger("apps.carts")


def _cart_with_items_qs():
    items_prefetch = Prefetch(
        "items",
        queryset=CartItem.objects.select_related(
            "sku",
            "sku__product",
            "sku__product__vendor",
        ).prefetch_related("sku__attributes__attribute"),
    )
    return Cart.objects.prefetch_related(items_prefetch)


def _ensure_session_key(request: Request) -> str:
    if not request.session.session_key:
        request.session.create()
    return str(request.session.session_key)


class CartService:

    @staticmethod
    def get_cart_or_none(request: Request) -> Cart | None:
        qs = _cart_with_items_qs()
        if request.user and request.user.is_authenticated:
            return qs.filter(user=request.user).first()
        session_key = request.session.session_key
        if not session_key:
            return None
        return qs.filter(session_key=session_key).first()

    @staticmethod
    def get_or_create_cart(request: Request) -> Cart:
        if request.user and request.user.is_authenticated:
            cart, _ = Cart.objects.get_or_create(user=request.user)
            return cart
        session_key = _ensure_session_key(request)
        cart, _ = Cart.objects.get_or_create(session_key=session_key)
        return cart

    @staticmethod
    def _validate_sku_availability(sku: SKU, requested_quantity: int) -> None:
        if (
            not sku.is_active
            or not sku.product.is_active
            or sku.product.vendor.verification_status != Vendor.VerificationStatus.APPROVED
        ):
            raise ValidationError({"sku_id": "Выбранный вариант товара недоступен для заказа."})
        if requested_quantity > sku.stock:
            raise ValidationError(
                {
                    "quantity": (
                        f"Недостаточно товара на складе для '{sku.sku_code}'. "
                        f"Доступно: {sku.stock}."
                    )
                }
            )

    @classmethod
    @transaction.atomic
    def add_item(cls, *, request: Request, sku_id: int, quantity: int) -> Cart:
        cart = cls.get_or_create_cart(request)
        locked_cart = Cart.objects.select_for_update().get(pk=cart.pk)

        sku = (
            SKU.objects.select_related("product", "product__vendor")
            .filter(pk=sku_id)
            .first()
        )
        if sku is None:
            raise ValidationError({"sku_id": "Указанный SKU не найден."})

        existing_item = CartItem.objects.filter(cart=locked_cart, sku=sku).first()
        new_quantity = (existing_item.quantity + quantity) if existing_item else quantity

        cls._validate_sku_availability(sku, new_quantity)

        if existing_item:
            existing_item.quantity = new_quantity
            existing_item.save(update_fields=["quantity", "updated_at"])
        else:
            CartItem.objects.create(cart=locked_cart, sku=sku, quantity=new_quantity)

        logger.info(
            "cart_item_added",
            cart_id=locked_cart.id,
            sku_id=sku.id,
            quantity=new_quantity,
        )
        return _cart_with_items_qs().get(pk=locked_cart.pk)

    @classmethod
    @transaction.atomic
    def update_item(cls, *, request: Request, item_id: int, quantity: int) -> Cart:
        cart = cls.get_cart_or_none(request)
        if cart is None:
            raise NotFound("Корзина не найдена.")

        locked_cart = Cart.objects.select_for_update().get(pk=cart.pk)
        item = (
            CartItem.objects.select_related("sku", "sku__product", "sku__product__vendor")
            .filter(pk=item_id, cart=locked_cart)
            .first()
        )
        if item is None:
            raise NotFound("Позиция в корзине не найдена.")

        cls._validate_sku_availability(item.sku, quantity)
        item.quantity = quantity
        item.save(update_fields=["quantity", "updated_at"])

        logger.info(
            "cart_item_updated",
            cart_id=locked_cart.id,
            item_id=item.id,
            quantity=quantity,
        )
        return _cart_with_items_qs().get(pk=locked_cart.pk)

    @classmethod
    @transaction.atomic
    def remove_item(cls, *, request: Request, item_id: int) -> Cart:
        cart = cls.get_cart_or_none(request)
        if cart is None:
            raise NotFound("Корзина не найдена.")

        locked_cart = Cart.objects.select_for_update().get(pk=cart.pk)
        deleted_count, _ = CartItem.objects.filter(pk=item_id, cart=locked_cart).delete()
        if deleted_count == 0:
            raise NotFound("Позиция в корзине не найдена.")

        logger.info("cart_item_removed", cart_id=locked_cart.id, item_id=item_id)
        return _cart_with_items_qs().get(pk=locked_cart.pk)

    @staticmethod
    def serialize_empty_cart() -> dict[str, Any]:
        return {
            "id": None,
            "items": [],
            "total_items": 0,
            "total_amount": Decimal("0.00"),
        }