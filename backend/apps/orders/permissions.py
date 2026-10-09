
from typing import Any

from rest_framework.permissions import BasePermission
from rest_framework.request import Request
from rest_framework.views import APIView

from apps.orders.models import Order
from apps.users.models import User


class IsOrderParticipant(BasePermission):

    message = "У вас нет доступа к этому заказу."

    def has_permission(self, request: Request, view: APIView) -> bool:
        return bool(request.user and request.user.is_authenticated)

    def has_object_permission(self, request: Request, view: APIView, obj: Any) -> bool:
        user = request.user
        if getattr(user, "is_admin_role", False):
            return True
        if not isinstance(obj, Order):
            return False
        if obj.user_id == user.id:
            return True
        if user.role == User.Role.VENDOR:
            return obj.items.filter(sku__product__vendor__owner_id=user.id).exists()
        return False


class IsOrderVendorOrAdmin(BasePermission):

    message = "Изменять статус заказа может только продавец товаров этого заказа или администратор."

    def has_permission(self, request: Request, view: APIView) -> bool:
        user = request.user
        if not (user and user.is_authenticated):
            return False
        return bool(getattr(user, "is_admin_role", False) or user.role == User.Role.VENDOR)

    def has_object_permission(self, request: Request, view: APIView, obj: Any) -> bool:
        user = request.user
        if getattr(user, "is_admin_role", False):
            return True
        if not isinstance(obj, Order):
            return False
        return obj.items.filter(sku__product__vendor__owner_id=user.id).exists()