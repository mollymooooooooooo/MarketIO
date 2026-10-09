
from django.contrib import admin
from django.db.models import QuerySet
from django.http import HttpRequest

from apps.payments.models import Payment


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ("transaction_id", "order", "amount", "status", "provider", "created_at")
    list_filter = ("status", "provider", "created_at")
    search_fields = ("transaction_id", "order__id", "order__user__email")
    readonly_fields = (
        "transaction_id",
        "order",
        "amount",
        "status",
        "provider",
        "failure_reason",
        "created_at",
        "updated_at",
    )

    def get_queryset(self, request: HttpRequest) -> QuerySet[Payment]:
        return super().get_queryset(request).select_related("order", "order__user")

    def has_add_permission(self, request: HttpRequest) -> bool:
        return False