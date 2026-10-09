
from typing import Any

from rest_framework.permissions import BasePermission
from rest_framework.request import Request
from rest_framework.views import APIView

from apps.catalog.models import SKU, Product


class IsProductOwner(BasePermission):

    message = "Вы можете управлять только товарами и SKU своего магазина."

    def has_permission(self, request: Request, view: APIView) -> bool:
        return bool(request.user and request.user.is_authenticated)

    def has_object_permission(self, request: Request, view: APIView, obj: Any) -> bool:
        user = request.user
        if getattr(user, "is_admin_role", False):
            return True
        if isinstance(obj, Product):
            return obj.vendor.owner_id == user.id
        if isinstance(obj, SKU):
            return obj.product.vendor.owner_id == user.id
        return False