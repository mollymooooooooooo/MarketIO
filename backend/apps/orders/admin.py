
from decimal import Decimal
from typing import Any

from django import forms
from django.contrib import admin
from django.db.models import QuerySet
from django.http import HttpRequest

from apps.orders.models import Order, OrderItem
from apps.orders.services import ALLOWED_STATUS_TRANSITIONS, OrderService


class OrderAdminForm(forms.ModelForm):

    class Meta:
        model = Order
        fields = ("status",)

    def clean_status(self) -> str:
        new_status: str = self.cleaned_data["status"]
        if self.instance and self.instance.pk:
            current_status = Order.objects.values_list("status", flat=True).get(pk=self.instance.pk)
            if new_status != current_status:
                allowed = ALLOWED_STATUS_TRANSITIONS.get(current_status, set())
                if new_status not in allowed:
                    raise forms.ValidationError(
                        f"Недопустимый переход статуса: '{current_status}' -> '{new_status}'."
                    )
        return new_status


class OrderItemInline(admin.TabularInline):

    model = OrderItem
    extra = 0
    can_delete = False
    fields = ("sku", "product_name_snapshot", "quantity", "unit_price", "line_total_display")
    readonly_fields = ("sku", "product_name_snapshot", "quantity", "unit_price", "line_total_display")

    def get_queryset(self, request: HttpRequest) -> QuerySet[OrderItem]:
        return super().get_queryset(request).select_related("sku", "sku__product")

    @admin.display(description="Сумма позиции")
    def line_total_display(self, obj: OrderItem) -> Decimal:
        return obj.line_total

    def has_add_permission(self, request: HttpRequest, obj: Any = None) -> bool:
        return False


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    form = OrderAdminForm
    list_display = ("id", "user", "status", "total_amount", "created_at")
    list_filter = ("status", "created_at")
    search_fields = ("id", "user__email", "items__product_name_snapshot", "items__sku__sku_code")
    readonly_fields = ("user", "total_amount", "shipping_address", "created_at", "updated_at")
    inlines = (OrderItemInline,)

    def get_queryset(self, request: HttpRequest) -> QuerySet[Order]:
        return super().get_queryset(request).select_related("user")

    def has_add_permission(self, request: HttpRequest) -> bool:
        return False

    def save_model(self, request: HttpRequest, obj: Order, form: forms.ModelForm, change: bool) -> None:
        if change and "status" in form.changed_data:
            OrderService.change_status(
                order=obj,
                new_status=obj.status,
                actor=request.user,
            )
            return
        super().save_model(request, obj, form, change)