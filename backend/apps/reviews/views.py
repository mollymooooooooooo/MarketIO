
from django.shortcuts import get_object_or_404
from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import generics, status
from rest_framework.permissions import AllowAny, BasePermission, IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.catalog.models import Product
from apps.reviews.models import Review
from apps.reviews.serializers import (
    ReviewCreateSerializer,
    ReviewSerializer,
    ReviewUpdateSerializer,
)
from apps.reviews.services import ReviewService
from apps.users.permissions import IsOwnerOrAdmin


class ProductReviewListCreateView(generics.ListCreateAPIView):

    serializer_class = ReviewSerializer
    permission_classes = [IsAuthenticated]

    def get_permissions(self) -> list[BasePermission]:
        if self.request.method == "GET":
            return [AllowAny()]
        return [IsAuthenticated()]

    def get_product(self) -> Product:
        return get_object_or_404(
            Product.objects.select_related("vendor"),
            slug=self.kwargs["product_slug"],
        )

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Review.objects.none()
        return Review.objects.select_related("user").filter(
            product__slug=self.kwargs["product_slug"]
        )

    @extend_schema(
        tags=["Reviews"],
        summary="Список отзывов товара",
        responses={200: ReviewSerializer(many=True)},
    )
    def get(self, request: Request, *args, **kwargs) -> Response:
        return super().get(request, *args, **kwargs)

    @extend_schema(
        tags=["Reviews"],
        summary="Оставить отзыв на товар",
        request=ReviewCreateSerializer,
        responses={201: ReviewSerializer},
    )
    def post(self, request: Request, *args, **kwargs) -> Response:
        product = self.get_product()
        serializer = ReviewCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        review = ReviewService.create_review(
            user=request.user,
            product=product,
            rating=serializer.validated_data["rating"],
            text=serializer.validated_data.get("text", ""),
        )
        return Response(ReviewSerializer(review).data, status=status.HTTP_201_CREATED)


class ReviewDetailView(APIView):

    permission_classes = [IsAuthenticated, IsOwnerOrAdmin]

    def _get_review(self, request: Request, pk: int) -> Review:
        review = get_object_or_404(Review.objects.select_related("user", "product"), pk=pk)
        self.check_object_permissions(request, review)
        return review

    @extend_schema(
        tags=["Reviews"],
        summary="Обновить отзыв (автор или admin)",
        request=ReviewUpdateSerializer,
        responses={200: ReviewSerializer},
    )
    def patch(self, request: Request, pk: int) -> Response:
        review = self._get_review(request, pk)
        serializer = ReviewUpdateSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        updated = ReviewService.update_review(
            review=review,
            rating=serializer.validated_data.get("rating"),
            text=serializer.validated_data.get("text"),
        )
        return Response(ReviewSerializer(updated).data, status=status.HTTP_200_OK)

    @extend_schema(
        tags=["Reviews"],
        summary="Удалить отзыв (автор или admin)",
        responses={204: OpenApiResponse(description="Отзыв удален")},
    )
    def delete(self, request: Request, pk: int) -> Response:
        review = self._get_review(request, pk)
        ReviewService.delete_review(review=review)
        return Response(status=status.HTTP_204_NO_CONTENT)