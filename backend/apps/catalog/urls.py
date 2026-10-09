
from rest_framework.routers import DefaultRouter

from apps.catalog.views import (
    CategoryViewSet,
    ProductAttributeViewSet,
    ProductViewSet,
)

app_name = "catalog"

router = DefaultRouter()
router.register("categories", CategoryViewSet, basename="category")
router.register("attributes", ProductAttributeViewSet, basename="attribute")
router.register("products", ProductViewSet, basename="product")

urlpatterns = router.urls