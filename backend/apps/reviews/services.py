
from decimal import Decimal

import structlog
from django.db import IntegrityError, transaction
from django.db.models import Avg
from rest_framework.exceptions import ValidationError

from apps.catalog.models import Product
from apps.reviews.models import Review
from apps.users.models import User
from apps.vendors.models import Vendor

logger = structlog.get_logger("apps.reviews")


class ReviewService:

    @staticmethod
    def _recalculate_vendor_rating(vendor_id: int) -> None:
        vendor = Vendor.objects.select_for_update().get(pk=vendor_id)
        avg_val = Review.objects.filter(product__vendor_id=vendor_id).aggregate(
            avg=Avg("rating")
        )["avg"]
        vendor.rating = Decimal(str(round(avg_val, 2))) if avg_val is not None else Decimal("0.00")
        vendor.save(update_fields=["rating", "updated_at"])

    @classmethod
    @transaction.atomic
    def create_review(
        cls,
        *,
        user: User,
        product: Product,
        rating: int,
        text: str = "",
    ) -> Review:
        if product.vendor.owner_id == user.id:
            raise ValidationError({"product": "Нельзя оставлять отзыв на собственный товар."})

        try:
            review = Review.objects.create(
                user=user,
                product=product,
                rating=rating,
                text=text.strip(),
            )
        except IntegrityError as exc:
            raise ValidationError(
                {"product": "Вы уже оставили отзыв на этот товар."}
            ) from exc

        cls._recalculate_vendor_rating(product.vendor_id)
        logger.info("review_created", review_id=review.id, product_id=product.id, rating=rating)
        return review

    @classmethod
    @transaction.atomic
    def update_review(
        cls,
        *,
        review: Review,
        rating: int | None = None,
        text: str | None = None,
    ) -> Review:
        locked = Review.objects.select_for_update().select_related("product").get(pk=review.pk)
        updated_fields: list[str] = []

        if rating is not None:
            locked.rating = rating
            updated_fields.append("rating")
        if text is not None:
            locked.text = text.strip()
            updated_fields.append("text")

        if updated_fields:
            updated_fields.append("updated_at")
            locked.save(update_fields=updated_fields)
            if "rating" in updated_fields:
                cls._recalculate_vendor_rating(locked.product.vendor_id)
            logger.info("review_updated", review_id=locked.id, fields=updated_fields)

        return locked

    @classmethod
    @transaction.atomic
    def delete_review(cls, *, review: Review) -> None:
        locked = Review.objects.select_for_update().select_related("product").get(pk=review.pk)
        vendor_id = locked.product.vendor_id
        review_id = locked.id
        locked.delete()
        cls._recalculate_vendor_rating(vendor_id)
        logger.info("review_deleted", review_id=review_id)