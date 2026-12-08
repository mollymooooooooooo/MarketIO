
from django.db.models import Prefetch, QuerySet
from drf_spectacular.utils import (
    OpenApiParameter,
    OpenApiResponse,
    extend_schema,
    extend_schema_view,
)
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import BasePermission, IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response

from apps.orders.models import Order, OrderItem
from apps.orders.permissions import IsOrderParticipant, IsOrderVendorOrAdmin
from apps.orders.serializers import (
    OrderCreateSerializer,
    OrderSerializer,
    OrderStatusUpdateSerializer,
)
from apps.orders.services import OrderService
from apps.users.models import User


@extend_schema_view(
    list=extend_schema(
        tags=["Orders"],
        summary="Список заказов",
        description=(
            "Покупатель видит свои заказы; продавец — заказы со своими товарами "
            "(только позиции своего магазина; ?scope=customer покажет личные покупки продавца); "
            "администратор — все заказы."
        ),
        parameters=[
            OpenApiParameter(
                name="scope",
                type=str,
                required=False,
                description="Для продавца: передайте 'customer', чтобы получить свои личные покупки.",
            )
        ],
        responses={200: OrderSerializer(many=True)},
    ),
    retrieve=extend_schema(
        tags=["Orders"],
        summary="Детали заказа",
        responses={200: OrderSerializer},
    ),
    create=extend_schema(
        tags=["Orders"],
        summary="Оформить заказ из корзины",
        description=(
            "Атомарно проверяет и списывает остатки SKU (SELECT FOR UPDATE), "
            "фиксирует снапшоты цен и очищает корзину."
        ),
        request=OrderCreateSerializer,
        responses={
            201: OrderSerializer,
            400: OpenApiResponse(description="Корзина пуста или недостаточно остатка SKU"),
        },
    ),
)
class OrderViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.CreateModelMixin,
    viewsets.GenericViewSet,
):

    serializer_class = OrderSerializer
    filterset_fields = ("status",)
    ordering_fields = ("created_at", "total_amount")
    ordering = ("-created_at",)
    permission_classes = [IsAuthenticated]

    def get_permissions(self) -> list[BasePermission]:
        if self.action in ("list", "create"):
            return [IsAuthenticated()]
        if self.action == "update_status":
            return [IsAuthenticated(), IsOrderVendorOrAdmin()]
        return [IsAuthenticated(), IsOrderParticipant()]

    def _is_vendor_scope(self) -> bool:
        user = self.request.user
        return (
            user.is_authenticated
            and not getattr(user, "is_admin_role", False)
            and user.role == User.Role.VENDOR
            and self.request.query_params.get("scope") != "customer"
        )

    def get_queryset(self) -> QuerySet[Order]:
        if getattr(self, "swagger_fake_view", False):
            return Order.objects.none()

        user = self.request.user
        full_items_prefetch = Prefetch(
            "items",
            queryset=OrderItem.objects.select_related(
                "sku",
                "sku__product",
                "sku__product__vendor",
            ),
        )

        if getattr(user, "is_admin_role", False):
            return Order.objects.select_related("user").prefetch_related(full_items_prefetch)

        if self._is_vendor_scope():
            vendor_items_prefetch = Prefetch(
                "items",
                queryset=OrderItem.objects.select_related(
                    "sku",
                    "sku__product",
                    "sku__product__vendor",
                ).filter(sku__product__vendor__owner=user),
            )
            return (
                Order.objects.select_related("user")
                .filter(items__sku__product__vendor__owner=user)
                .distinct()
                .prefetch_related(vendor_items_prefetch)
            )

        return (
            Order.objects.select_related("user")
            .filter(user=user)
            .prefetch_related(full_items_prefetch)
        )

    def create(self, request: Request, *args, **kwargs) -> Response:
        serializer = OrderCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        order = OrderService.create_from_cart(
            user=request.user,
            shipping_address=serializer.validated_data["shipping_address"],
        )
        return Response(OrderSerializer(order).data, status=status.HTTP_201_CREATED)

    @extend_schema(
        tags=["Orders"],
        summary="Изменить статус заказа (только vendor/admin)",
        request=OrderStatusUpdateSerializer,
        responses={200: OrderSerializer},
    )
    @action(detail=True, methods=["patch"], url_path="status")
    def update_status(self, request: Request, pk: str | None = None) -> Response:
        order = self.get_object()
        serializer = OrderStatusUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        updated_order = OrderService.change_status(
            order=order,
            new_status=serializer.validated_data["status"],
            actor=request.user,
        )

        scoped_order = self.get_queryset().get(pk=updated_order.pk)
        return Response(OrderSerializer(scoped_order).data, status=status.HTTP_200_OK)