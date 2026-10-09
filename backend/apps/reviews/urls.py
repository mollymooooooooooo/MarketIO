
from django.urls import path

from apps.reviews.views import ProductReviewListCreateView, ReviewDetailView

app_name = "reviews"

urlpatterns = [
    path(
        "products/<slug:product_slug>/reviews/",
        ProductReviewListCreateView.as_view(),
        name="product-reviews",
    ),
    path(
        "reviews/<int:pk>/",
        ReviewDetailView.as_view(),
        name="review-detail",
    ),
]