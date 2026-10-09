
from rest_framework.routers import DefaultRouter

from apps.vendors.views import VendorViewSet

app_name = "vendors"

router = DefaultRouter()
router.register("", VendorViewSet, basename="vendor")

urlpatterns = router.urls