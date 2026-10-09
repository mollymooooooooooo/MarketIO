
from django.db.models import Q, QuerySet
from drf_spectacular.utils import OpenApiResponse, extend_schema, extend_schema_view
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import NotFound
from rest_framework.permissions import AllowAny, BasePermission, IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response

from apps.users.permissions import IsOwnerOrAdmin
from apps.vendors.models import Vendor
from apps.vendors.permissions import IsAdminRole, IsVendor, IsVendorOrAdmin
from apps.vendors.serializers import (
    VendorCreateSerializer,
    VendorSerializer,
    VendorUpdateSerializer,
    VendorVerifySerializer,
)
from apps.vendors.services import VendorService


@extend_schema_view(
    list=extend_schema(
        tags=["Vendors"],
        summary="Список магазинов",
        description=(
            "Возвращает подтвержденные магазины. Авторизованный продавец дополнительно видит "
            "свой магазин в любом статусе, администратор — все магазины."
        ),
        responses={200: VendorSerializer(many=True)},
    ),
    retrieve=extend_schema(
        tags=["Vendors"],
        summary="Детальная информация о магазине",
        responses={200: VendorSerializer},
    ),
    create=extend_schema(
        tags=["Vendors"],
        summary="Создать магазин (стать продавцом)",
        description=(
            "Создает профиль продавца в статусе pending и переводит роль пользователя в vendor."
        ),
        request=VendorCreateSerializer,
        responses={
            201: VendorSerializer,
            400: OpenApiResponse(description="Ошибка валидации или магазин уже существует"),
        },
    ),
    update=extend_schema(
        tags=["Vendors"],
        summary="Полностью обновить магазин",
        request=VendorUpdateSerializer,
        responses={200: VendorSerializer},
    ),
    partial_update=extend_schema(
        tags=["Vendors"],
        summary="Частично обновить магазин",
        request=VendorUpdateSerializer,
        responses={200: VendorSerializer},
    ),
    destroy=extend_schema(
        tags=["Vendors"],
        summary="Удалить магазин",
        responses={204: OpenApiResponse(description="Магазин удален")},
    ),
)
class VendorViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.CreateModelMixin,
    mixins.UpdateModelMixin,
    mixins.DestroyModelMixin,
    viewsets.GenericViewSet,
):

    queryset = Vendor.objects.select_related("owner").all()
    serializer_class = VendorSerializer
    lookup_field = "slug"
    filterset_fields = ("verification_status",)
    search_fields = ("name", "description")
    ordering_fields = ("rating", "created_at", "name")
    ordering = ("-rating", "-created_at")

    permission_classes = [IsAuthenticated]

    def get_permissions(self) -> list[BasePermission]:
        if self.action in ("list", "retrieve"):
            return [AllowAny()]
        if self.action == "create":
            return [IsAuthenticated()]
        if self.action == "me":
            return [IsAuthenticated(), IsVendor()]
        if self.action == "verify":
            return [IsAuthenticated(), IsAdminRole()]
        return [IsAuthenticated(), IsVendorOrAdmin(), IsOwnerOrAdmin()]

    def get_queryset(self) -> QuerySet[Vendor]:
        if getattr(self, "swagger_fake_view", False):
            return Vendor.objects.none()

        base_qs = Vendor.objects.select_related("owner")
        user = self.request.user

        if user.is_authenticated and getattr(user, "is_admin_role", False):
            return base_qs
        if user.is_authenticated:
            return base_qs.filter(
                Q(verification_status=Vendor.VerificationStatus.APPROVED) | Q(owner=user)
            )
        return base_qs.filter(verification_status=Vendor.VerificationStatus.APPROVED)

    def create(self, request: Request, *args, **kwargs) -> Response:
        serializer = VendorCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        vendor = VendorService.create_vendor(
            owner=request.user,
            name=data["name"],
            description=data.get("description", ""),
            slug=data.get("slug"),
        )
        return Response(VendorSerializer(vendor).data, status=status.HTTP_201_CREATED)

    def update(self, request: Request, *args, **kwargs) -> Response:
        partial = kwargs.pop("partial", False)
        vendor = self.get_object()
        serializer = VendorUpdateSerializer(
            data=request.data,
            partial=partial,
            context={"vendor": vendor},
        )
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        updated_vendor = VendorService.update_vendor(
            vendor=vendor,
            name=data.get("name"),
            description=data.get("description"),
            slug=data.get("slug"),
        )
        return Response(VendorSerializer(updated_vendor).data, status=status.HTTP_200_OK)

    def partial_update(self, request: Request, *args, **kwargs) -> Response:
        kwargs["partial"] = True
        return self.update(request, *args, **kwargs)

    def destroy(self, request: Request, *args, **kwargs) -> Response:
        vendor = self.get_object()
        VendorService.delete_vendor(vendor=vendor)
        return Response(status=status.HTTP_204_NO_CONTENT)

    @extend_schema(
        tags=["Vendors"],
        summary="Профиль магазина текущего продавца",
        responses={200: VendorSerializer, 404: OpenApiResponse(description="Магазин не найден")},
    )
    @action(detail=False, methods=["get"], url_path="me")
    def me(self, request: Request) -> Response:
        vendor = Vendor.objects.select_related("owner").filter(owner=request.user).first()
        if vendor is None:
            raise NotFound("Профиль продавца для текущего пользователя не найден.")
        return Response(VendorSerializer(vendor).data, status=status.HTTP_200_OK)

    @extend_schema(
        tags=["Vendors"],
        summary="Верифицировать или отклонить продавца (только admin)",
        request=VendorVerifySerializer,
        responses={200: VendorSerializer},
    )
    @action(detail=True, methods=["patch"], url_path="verify")
    def verify(self, request: Request, slug: str | None = None) -> Response:
        vendor = self.get_object()
        serializer = VendorVerifySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        updated_vendor = VendorService.set_verification_status(
            vendor=vendor,
            verification_status=serializer.validated_data["verification_status"],
            moderator=request.user,
        )
        return Response(VendorSerializer(updated_vendor).data, status=status.HTTP_200_OK)