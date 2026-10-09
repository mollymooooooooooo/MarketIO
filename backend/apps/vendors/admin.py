
from django.contrib import admin, messages
from django.db.models import QuerySet
from django.http import HttpRequest

from apps.vendors.models import Vendor
from apps.vendors.services import VendorService


@admin.register(Vendor)
class VendorAdmin(admin.ModelAdmin):
    list_display = ("name", "slug", "owner", "verification_status", "rating", "created_at")
    list_filter = ("verification_status", "created_at")
    search_fields = ("name", "slug", "owner__email")
    prepopulated_fields = {"slug": ("name",)}
    autocomplete_fields = ("owner",)
    readonly_fields = ("rating", "created_at", "updated_at")
    actions = ("approve_vendors", "reject_vendors")

    def get_queryset(self, request: HttpRequest) -> QuerySet[Vendor]:
        return super().get_queryset(request).select_related("owner")

    @admin.action(description="Одобрить выбранных продавцов (approve)")
    def approve_vendors(self, request: HttpRequest, queryset: QuerySet[Vendor]) -> None:
        updated = 0
        for vendor in queryset.select_related("owner"):
            VendorService.set_verification_status(
                vendor=vendor,
                verification_status=Vendor.VerificationStatus.APPROVED,
                moderator=request.user,
            )
            updated += 1
        self.message_user(
            request,
            f"Одобрено продавцов: {updated}. Владельцам отправлены уведомления.",
            level=messages.SUCCESS,
        )

    @admin.action(description="Отклонить выбранных продавцов (reject)")
    def reject_vendors(self, request: HttpRequest, queryset: QuerySet[Vendor]) -> None:
        updated = 0
        for vendor in queryset.select_related("owner"):
            VendorService.set_verification_status(
                vendor=vendor,
                verification_status=Vendor.VerificationStatus.REJECTED,
                moderator=request.user,
            )
            updated += 1
        self.message_user(
            request,
            f"Отклонено заявок продавцов: {updated}. Владельцам отправлены уведомления.",
            level=messages.WARNING,
        )