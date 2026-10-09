
from django.db.models import QuerySet
from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import generics, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response

from apps.payments.models import Payment
from apps.payments.serializers import PaymentCreateSerializer, PaymentSerializer
from apps.payments.services import PaymentService


class PaymentListCreateView(generics.ListCreateAPIView):

    serializer_class = PaymentSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self) -> QuerySet[Payment]:
        if getattr(self, "swagger_fake_view", False):
            return Payment.objects.none()
        qs = Payment.objects.select_related("order")
        if getattr(self.request.user, "is_admin_role", False):
            return qs
        return qs.filter(order__user=self.request.user)

    @extend_schema(
        tags=["Payments"],
        summary="История платежей текущего пользователя",
        responses={200: PaymentSerializer(many=True)},
    )
    def get(self, request: Request, *args, **kwargs) -> Response:
        return super().get(request, *args, **kwargs)

    @extend_schema(
        tags=["Payments"],
        summary="Эмулировать оплату заказа",
        description=(
            "Проводит эмулируемый платеж. При успехе переводит заказ из pending в paid. "
            "Параметр simulate_failure=true позволяет проверить обработку отказа шлюза."
        ),
        request=PaymentCreateSerializer,
        responses={
            201: PaymentSerializer,
            400: OpenApiResponse(description="Заказ не найден или уже оплачен/отменен"),
        },
    )
    def post(self, request: Request, *args, **kwargs) -> Response:
        serializer = PaymentCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        payment = PaymentService.process_order_payment(
            order_id=data["order_id"],
            user=request.user,
            provider=data.get("provider", "mock_gateway"),
            simulate_failure=data.get("simulate_failure", False),
        )
        return Response(PaymentSerializer(payment).data, status=status.HTTP_201_CREATED)