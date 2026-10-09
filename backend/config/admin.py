
from django.contrib import admin
from django.contrib.admin.apps import AdminConfig
from django.http import HttpRequest


class MarketplaceAdminSite(admin.AdminSite):

    site_header = "Multi-Vendor Marketplace — Панель администратора"
    site_title = "Marketplace Admin"
    index_title = "Управление маркетплейсом"

    def has_permission(self, request: HttpRequest) -> bool:
        user = request.user
        return bool(
            user.is_active
            and user.is_staff
            and getattr(user, "is_admin_role", False)
        )


class MarketplaceAdminConfig(AdminConfig):

    default_site = "config.admin.MarketplaceAdminSite"