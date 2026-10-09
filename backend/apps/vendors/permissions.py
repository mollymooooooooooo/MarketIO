
from rest_framework.permissions import BasePermission
from rest_framework.request import Request
from rest_framework.views import APIView

from apps.users.models import User
from apps.vendors.models import Vendor


class IsAdminRole(BasePermission):

    message = "Действие доступно только администратору."

    def has_permission(self, request: Request, view: APIView) -> bool:
        user = request.user
        return bool(user and user.is_authenticated and getattr(user, "is_admin_role", False))


class IsVendor(BasePermission):

    message = "Доступ разрешен только зарегистрированному продавцу."

    def has_permission(self, request: Request, view: APIView) -> bool:
        user = request.user
        if not (user and user.is_authenticated):
            return False
        if user.role != User.Role.VENDOR:
            return False
        return Vendor.objects.filter(owner_id=user.id).exists()


class IsApprovedVendor(BasePermission):

    message = "Магазин должен пройти верификацию администратора перед выполнением этого действия."

    def has_permission(self, request: Request, view: APIView) -> bool:
        user = request.user
        if not (user and user.is_authenticated):
            return False
        if getattr(user, "is_admin_role", False):
            return True
        if user.role != User.Role.VENDOR:
            return False
        return Vendor.objects.filter(
            owner_id=user.id,
            verification_status=Vendor.VerificationStatus.APPROVED,
        ).exists()


class IsVendorOrAdmin(BasePermission):

    message = "Доступ разрешен только продавцам и администраторам."

    def has_permission(self, request: Request, view: APIView) -> bool:
        user = request.user
        if not (user and user.is_authenticated):
            return False
        return bool(
            getattr(user, "is_admin_role", False)
            or (user.role == User.Role.VENDOR and Vendor.objects.filter(owner_id=user.id).exists())
        )