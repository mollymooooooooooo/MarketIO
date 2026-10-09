
from django.urls import path

from apps.analytics.views import (
    VendorAnalyticsRefreshView,
    VendorSalesAnalyticsView,
    VendorSummaryAnalyticsView,
    VendorTimeseriesAnalyticsView,
    VendorTopSKUsAnalyticsView,
)

app_name = "analytics"

urlpatterns = [
    path("summary/", VendorSummaryAnalyticsView.as_view(), name="summary"),
    path("sales/", VendorSalesAnalyticsView.as_view(), name="sales"),
    path("top-skus/", VendorTopSKUsAnalyticsView.as_view(), name="top-skus"),
    path("timeseries/", VendorTimeseriesAnalyticsView.as_view(), name="timeseries"),
    path("refresh/", VendorAnalyticsRefreshView.as_view(), name="refresh"),
]