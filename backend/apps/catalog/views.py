
from collections import defaultdict
from typing import Any

from django.db.models import Q, QuerySet
from django.shortcuts import get_object_or_404
from drf_spectacular.utils import (
    OpenApiParameter,
    OpenApiResponse,
    extend_schema,
    extend_schema_view,
)
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import AllowAny, BasePermission, IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle

from apps.catalog.filters import ProductFilter
from apps.catalog.models import SKU, Category, Product, ProductAttribute
from apps.catalog.permissions import IsProductOwner
from apps.catalog.serializers import (
    CategorySerializer,
    CategoryTreeSerializer,
    ProductAttributeSerializer,
    ProductCreateSerializer,
    ProductSerializer,
    ProductUpdateSerializer,
    SemanticProductSerializer,
    SemanticSearchResponseSerializer,
    SKUInputSerializer,
    SKUSerializer,
    SKUUpdateSerializer,
)
from apps.catalog.services.catalog import CatalogService, build_product_queryset
from apps.catalog.services.embeddings import (
    get_recommended_products,
    get_similar_products,
    semantic_search_products,
)
from apps.vendors.models import Vendor
from apps.vendors.permissions import IsAdminRole, IsApprovedVendor


class ProductSearchThrottle(ScopedRateThrottle):

    def allow_request(self, request: Request, view) -> bool:
        view.throttle_scope = "search"
        return super().allow_request(request, view)


def _build_category_tree(categories: list[Category]) -> list[dict[str, Any]]:
    by_parent: dict[int | None, list[Category]] = defaultdict(list)
    for cat in categories:
        by_parent[cat.parent_id].append(cat)

    def serialize_node(cat: Category) -> dict[str, Any]:
        return {
            "id": cat.id,
            "name": cat.name,
            "slug": cat.slug,
            "description": cat.description,
            "children": [serialize_node(child) for child in by_parent.get(cat.id, [])],
        }

    return [serialize_node(root) for root in by_parent.get(None, [])]


@extend_schema_view(
    list=extend_schema(
        tags=["Catalog"],
        summary="Список или дерево категорий",
        parameters=[
            OpenApiParameter(
                name="tree",
                type=bool,
                required=False,
                description="Если true — вернуть вложенное дерево категорий без пагинации.",
            )
        ],
        responses={200: CategorySerializer(many=True)},
    ),
    retrieve=extend_schema(
        tags=["Catalog"],
        summary="Детали категории",
        responses={200: CategorySerializer},
    ),
    create=extend_schema(tags=["Catalog"], summary="Создать категорию (admin)"),
    update=extend_schema(tags=["Catalog"], summary="Обновить категорию (admin)"),
    partial_update=extend_schema(tags=["Catalog"], summary="Частично обновить категорию (admin)"),
    destroy=extend_schema(tags=["Catalog"], summary="Удалить категорию (admin)"),
)
class CategoryViewSet(viewsets.ModelViewSet):

    queryset = Category.objects.select_related("parent").all()
    serializer_class = CategorySerializer
    lookup_field = "slug"
    permission_classes = [IsAuthenticated]

    def get_permissions(self) -> list[BasePermission]:
        if self.action in ("list", "retrieve"):
            return [AllowAny()]
        return [IsAuthenticated(), IsAdminRole()]

    def list(self, request: Request, *args, **kwargs) -> Response:
        if request.query_params.get("tree", "").lower() in ("1", "true", "yes"):
            categories = list(Category.objects.all().order_by("name"))
            tree = _build_category_tree(categories)
            serializer = CategoryTreeSerializer(tree, many=True)
            return Response(serializer.data, status=status.HTTP_200_OK)
        return super().list(request, *args, **kwargs)


@extend_schema_view(
    list=extend_schema(
        tags=["Catalog"],
        summary="Справочник атрибутов товаров и их значений",
        responses={200: ProductAttributeSerializer(many=True)},
    ),
    retrieve=extend_schema(
        tags=["Catalog"],
        summary="Детали атрибута",
        responses={200: ProductAttributeSerializer},
    ),
)
class ProductAttributeViewSet(viewsets.ReadOnlyModelViewSet):

    queryset = ProductAttribute.objects.prefetch_related("values").all()
    serializer_class = ProductAttributeSerializer
    lookup_field = "slug"
    permission_classes = [AllowAny]


@extend_schema_view(
    list=extend_schema(
        tags=["Catalog"],
        summary="Каталог товаров с фильтрами и полнотекстовым поиском",
        description=(
            "Фильтры: category (slug/id, включая подкатегории), vendor (slug/id), "
            "price_min, price_max, in_stock, q (PostgreSQL FTS). "
            "Сортировка: ordering=min_price,-min_price,-avg_rating,-created_at."
        ),
        responses={200: ProductSerializer(many=True)},
    ),
    retrieve=extend_schema(
        tags=["Catalog"],
        summary="Карточка товара с SKU и агрегированным рейтингом",
        responses={200: ProductSerializer},
    ),
    create=extend_schema(
        tags=["Catalog"],
        summary="Создать товар (верифицированный продавец)",
        request=ProductCreateSerializer,
        responses={201: ProductSerializer},
    ),
    update=extend_schema(
        tags=["Catalog"],
        summary="Обновить товар (владелец или admin)",
        request=ProductUpdateSerializer,
        responses={200: ProductSerializer},
    ),
    partial_update=extend_schema(
        tags=["Catalog"],
        summary="Частично обновить товар (владелец или admin)",
        request=ProductUpdateSerializer,
        responses={200: ProductSerializer},
    ),
    destroy=extend_schema(
        tags=["Catalog"],
        summary="Удалить товар (владелец или admin)",
        responses={204: OpenApiResponse(description="Товар удален")},
    ),
)
class ProductViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.CreateModelMixin,
    mixins.UpdateModelMixin,
    mixins.DestroyModelMixin,
    viewsets.GenericViewSet,
):

    serializer_class = ProductSerializer
    lookup_field = "slug"
    filterset_class = ProductFilter
    ordering_fields = ("created_at", "min_price", "avg_rating", "name")
    ordering = ("-created_at",)
    permission_classes = [IsAuthenticated]

    def get_permissions(self) -> list[BasePermission]:
        if self.action in ("list", "retrieve", "search", "similar"):
            return [AllowAny()]
        if self.action == "recommended":
            return [IsAuthenticated()]
        if self.action == "create":
            return [IsAuthenticated(), IsApprovedVendor()]
        return [IsAuthenticated(), IsProductOwner()]

    def get_queryset(self) -> QuerySet[Product]:
        if getattr(self, "swagger_fake_view", False):
            return Product.objects.none()

        base_qs = build_product_queryset()
        user = self.request.user

        if user.is_authenticated and getattr(user, "is_admin_role", False):
            return base_qs

        public_filter = Q(
            is_active=True,
            vendor__verification_status=Vendor.VerificationStatus.APPROVED,
        )
        if user.is_authenticated:
            return base_qs.filter(public_filter | Q(vendor__owner=user))
        return base_qs.filter(public_filter)

    def create(self, request: Request, *args, **kwargs) -> Response:
        serializer = ProductCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        vendor = Vendor.objects.filter(owner=request.user).first()
        if vendor is None:
            raise ValidationError({"vendor": "Для создания товара необходим профиль магазина."})

        product = CatalogService.create_product(
            vendor=vendor,
            category=data["category"],
            name=data["name"],
            description=data.get("description", ""),
            image_url=data.get("image_url", ""),
            slug=data.get("slug"),
            is_active=data.get("is_active", True),
            skus_data=data.get("skus", []),
        )
        return Response(ProductSerializer(product).data, status=status.HTTP_201_CREATED)

    def update(self, request: Request, *args, **kwargs) -> Response:
        partial = kwargs.pop("partial", False)
        product = self.get_object()
        serializer = ProductUpdateSerializer(data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        updated = CatalogService.update_product(
            product=product,
            category=data.get("category"),
            name=data.get("name"),
            description=data.get("description"),
            image_url=data.get("image_url"),
            slug=data.get("slug"),
            is_active=data.get("is_active"),
        )
        return Response(ProductSerializer(updated).data, status=status.HTTP_200_OK)

    def partial_update(self, request: Request, *args, **kwargs) -> Response:
        kwargs["partial"] = True
        return self.update(request, *args, **kwargs)

    def destroy(self, request: Request, *args, **kwargs) -> Response:
        product = self.get_object()
        CatalogService.delete_product(product=product)
        return Response(status=status.HTTP_204_NO_CONTENT)

    @extend_schema(
        tags=["Catalog"],
        summary="Добавить SKU к товару (владелец или admin)",
        request=SKUInputSerializer,
        responses={201: SKUSerializer},
    )
    @action(detail=True, methods=["post"], url_path="skus")
    def add_sku(self, request: Request, slug: str | None = None) -> Response:
        product = self.get_object()
        serializer = SKUInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        sku = CatalogService.create_sku(
            product=product,
            sku_code=data["sku_code"],
            price=data["price"],
            stock=data.get("stock", 0),
            is_active=data.get("is_active", True),
            attribute_value_ids=data.get("attribute_value_ids", []),
        )
        return Response(SKUSerializer(sku).data, status=status.HTTP_201_CREATED)

    @extend_schema(
        tags=["Catalog"],
        summary="Обновить или удалить SKU товара (владелец или admin)",
        request=SKUUpdateSerializer,
        responses={
            200: SKUSerializer,
            204: OpenApiResponse(description="SKU удален"),
        },
    )
    @action(detail=True, methods=["patch", "delete"], url_path=r"skus/(?P<sku_id>\d+)")
    def manage_sku(
        self,
        request: Request,
        slug: str | None = None,
        sku_id: str | None = None,
    ) -> Response:
        product = self.get_object()
        sku = get_object_or_404(SKU, pk=sku_id, product=product)

        if request.method == "DELETE":
            CatalogService.delete_sku(sku=sku)
            return Response(status=status.HTTP_204_NO_CONTENT)

        serializer = SKUUpdateSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        updated_sku = CatalogService.update_sku(
            sku=sku,
            sku_code=data.get("sku_code"),
            price=data.get("price"),
            stock=data.get("stock"),
            is_active=data.get("is_active"),
            attribute_value_ids=data.get("attribute_value_ids"),
        )
        return Response(SKUSerializer(updated_sku).data, status=status.HTTP_200_OK)

    @extend_schema(
        tags=["Semantic Search"],
        summary="Семантический поиск товаров (pgvector + fallback FTS)",
        description=(
            "Кодирует запрос моделью all-MiniLM-L6-v2 (с кэшем в Redis на 1 час) и выполняет "
            "ANN-поиск по HNSW-индексу (cosine distance), возвращая топ-20 товаров. "
            "При отсутствии эмбеддингов автоматически переключается на PostgreSQL FTS."
        ),
        parameters=[
            OpenApiParameter(
                name="q",
                type=str,
                required=True,
                description="Поисковый запрос на естественном языке (например, 'теплая зимняя куртка').",
            )
        ],
        responses={
            200: SemanticSearchResponseSerializer,
            400: OpenApiResponse(description="Пустой параметр q"),
        },
    )
    @action(
        detail=False,
        methods=["get"],
        url_path="search",
        throttle_classes=[ProductSearchThrottle],
    )
    def search(self, request: Request) -> Response:
        query_text = request.query_params.get("q", "").strip()
        if not query_text:
            raise ValidationError({"q": "Параметр поискового запроса 'q' обязателен."})

        products, mode = semantic_search_products(
            base_qs=self.get_queryset(),
            query_text=query_text,
            limit=20,
        )
        return Response(
            {
                "query": query_text,
                "mode": mode,
                "count": len(products),
                "results": SemanticProductSerializer(products, many=True).data,
            },
            status=status.HTTP_200_OK,
        )

    @extend_schema(
        tags=["Semantic Search"],
        summary="Похожие товары по эмбеддингу (топ-8)",
        responses={200: SemanticSearchResponseSerializer},
    )
    @action(detail=True, methods=["get"], url_path="similar")
    def similar(self, request: Request, slug: str | None = None) -> Response:
        product = self.get_object()
        products, mode = get_similar_products(
            base_qs=self.get_queryset(),
            product=product,
            limit=8,
        )
        return Response(
            {
                "mode": mode,
                "count": len(products),
                "results": SemanticProductSerializer(products, many=True).data,
            },
            status=status.HTTP_200_OK,
        )

    @extend_schema(
        tags=["Semantic Search"],
        summary="Персональные рекомендации на основе истории заказов",
        description=(
            "Усредняет L2-нормированные эмбеддинги купленных пользователем товаров и ищет "
            "ближайшие еще не купленные позиции."
        ),
        responses={200: SemanticSearchResponseSerializer},
    )
    @action(detail=False, methods=["get"], url_path="recommended")
    def recommended(self, request: Request) -> Response:
        products, mode = get_recommended_products(
            base_qs=self.get_queryset(),
            user=request.user,
            limit=20,
        )
        return Response(
            {
                "mode": mode,
                "count": len(products),
                "results": SemanticProductSerializer(products, many=True).data,
            },
            status=status.HTTP_200_OK,
        )