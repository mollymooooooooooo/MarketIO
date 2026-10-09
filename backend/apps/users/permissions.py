
from typing import Any

from rest_framework.permissions import BasePermission
from rest_framework.request import Request
from rest_framework.views import APIView


class IsOwnerOrAdmin(BasePermission):

    message = "Доступ разрешен только владельцу ресурса или администратору."

    def has_permission(self, request: Request, view: APIView) -> bool:
        return bool(request.user and request.user.is_authenticated)

    def has_object_permission(self, request: Request, view: APIView, obj: Any) -> bool:
        user = request.user
        if getattr(user, "is_admin_role", False):
            return True
        if obj == user:
            return True
        if hasattr(obj, "user_id") and obj.user_id == user.id:
            return True
        if hasattr(obj, "owner_id") and obj.owner_id == user.id:
            return True
        return False