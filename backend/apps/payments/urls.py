
from django.urls import path

from apps.payments.views import PaymentListCreateView

app_name = "payments"

urlpatterns = [
    path("", PaymentListCreateView.as_view(), name="payment-list-create"),
]