
from django.urls import path

from apps.carts.views import CartDetailView, CartItemCreateView, CartItemDetailView

app_name = "carts"

urlpatterns = [
    path("", CartDetailView.as_view(), name="cart-detail"),
    path("items/", CartItemCreateView.as_view(), name="cart-item-add"),
    path("items/<int:item_id>/", CartItemDetailView.as_view(), name="cart-item-detail"),
]