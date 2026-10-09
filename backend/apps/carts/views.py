
from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.carts.serializers import (
    CartItemAddSerializer,
    CartItemUpdateSerializer,
    CartSerializer,
)
from apps.carts.services import CartService


class CartDetailView(APIView):

    permission_classes = [AllowAny]

    @extend_schema(
        tags=["Cart"],
        summary="Получить текущую корзину",
        responses={200: CartSerializer},
    )
    def get(self, request: Request) -> Response:
        cart = CartService.get_cart_or_none(request)
        if cart is None:
            return Response(CartService.serialize_empty_cart(), status=status.HTTP_200_OK)
        return Response(CartSerializer(cart).data, status=status.HTTP_200_OK)


class CartItemCreateView(APIView):

    permission_classes = [AllowAny]

    @extend_schema(
        tags=["Cart"],
        summary="Добавить SKU в корзину",
        description="Проверяет активность SKU и наличие остатка (quantity <= SKU.stock).",
        request=CartItemAddSerializer,
        responses={
            201: CartSerializer,
            400: OpenApiResponse(description="Недостаточно остатка или невалидный SKU"),
        },
    )
    def post(self, request: Request) -> Response:
        serializer = CartItemAddSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        cart = CartService.add_item(
            request=request,
            sku_id=serializer.validated_data["sku_id"],
            quantity=serializer.validated_data["quantity"],
        )
        return Response(CartSerializer(cart).data, status=status.HTTP_201_CREATED)


class CartItemDetailView(APIView):

    permission_classes = [AllowAny]

    @extend_schema(
        tags=["Cart"],
        summary="Обновить количество позиции в корзине",
        request=CartItemUpdateSerializer,
        responses={200: CartSerializer},
    )
    def patch(self, request: Request, item_id: int) -> Response:
        serializer = CartItemUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        cart = CartService.update_item(
            request=request,
            item_id=item_id,
            quantity=serializer.validated_data["quantity"],
        )
        return Response(CartSerializer(cart).data, status=status.HTTP_200_OK)

    @extend_schema(
        tags=["Cart"],
        summary="Удалить позицию из корзины",
        responses={200: CartSerializer},
    )
    def delete(self, request: Request, item_id: int) -> Response:
        cart = CartService.remove_item(request=request, item_id=item_id)
        return Response(CartSerializer(cart).data, status=status.HTTP_200_OK)