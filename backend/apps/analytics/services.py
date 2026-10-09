
from datetime import date, timedelta
from decimal import Decimal
import re
from typing import Any

import structlog
from django.core.cache import cache
from django.db import connection
from django.db.models import Sum
from django.db.models.functions import TruncMonth, TruncWeek
from django.utils import timezone
from rest_framework.exceptions import NotFound, ValidationError

from apps.analytics.models import VendorSalesDaily, VendorSummary, VendorTopSKU
from apps.users.models import User
from apps.vendors.models import Vendor

logger = structlog.get_logger("apps.analytics")

MATERIALIZED_VIEWS: tuple[str, ...] = (
    "mv_vendor_sales_daily",
    "mv_vendor_top_skus",
    "mv_vendor_summary",
)

LAST_REFRESH_CACHE_KEY = "analytics:last_refreshed_at"
_PERIOD_PATTERN = re.compile(r"^(\d{1,3})d$")


class AnalyticsService:

    @staticmethod
    def get_vendor_for_user(user: User) -> Vendor:
        vendor = Vendor.objects.select_related("owner").filter(owner_id=user.id).first()
        if vendor is None:
            raise NotFound("Профиль продавца для текущего пользователя не найден.")
        return vendor

    @staticmethod
    def refresh_materialized_views(*, concurrently: bool = True) -> dict[str, Any]:
        keyword = "CONCURRENTLY " if concurrently else ""
        refreshed: list[str] = []

        with connection.cursor() as cursor:
            for view_name in MATERIALIZED_VIEWS:
                cursor.execute(f"REFRESH MATERIALIZED VIEW {keyword}{view_name};")
                refreshed.append(view_name)

        refreshed_at = timezone.now().isoformat()
        cache.set(LAST_REFRESH_CACHE_KEY, refreshed_at, timeout=86400)
        logger.info(
            "analytics_materialized_views_refreshed",
            views=refreshed,
            concurrently=concurrently,
            refreshed_at=refreshed_at,
        )
        return {
            "refreshed_views": refreshed,
            "refreshed_at": refreshed_at,
        }

    @staticmethod
    def get_last_refreshed_at() -> str | None:
        return cache.get(LAST_REFRESH_CACHE_KEY)

    @classmethod
    def get_summary(cls, *, vendor: Vendor) -> dict[str, Any]:
        row = VendorSummary.objects.select_related("vendor").filter(vendor_id=vendor.id).first()
        if row is None:
            return {
                "vendor_id": vendor.id,
                "vendor_name": vendor.name,
                "total_revenue": Decimal("0.00"),
                "total_orders": 0,
                "avg_order_value": Decimal("0.00"),
                "conversion_rate": Decimal("0.00"),
                "last_refreshed_at": cls.get_last_refreshed_at(),
            }

        return {
            "vendor_id": row.vendor_id,
            "vendor_name": row.vendor.name,
            "total_revenue": row.total_revenue,
            "total_orders": row.total_orders,
            "avg_order_value": row.avg_order_value,
            "conversion_rate": row.conversion_rate,
            "last_refreshed_at": cls.get_last_refreshed_at(),
        }

    @staticmethod
    def get_sales(
        *,
        vendor: Vendor,
        date_from: date | None = None,
        date_to: date | None = None,
        granularity: str = "day",
    ) -> list[dict[str, Any]]:
        if date_from and date_to and date_from > date_to:
            raise ValidationError({"from": "Дата 'from' не может быть позже даты 'to'."})

        qs = VendorSalesDaily.objects.select_related("vendor").filter(vendor_id=vendor.id)
        if date_from is not None:
            qs = qs.filter(date__gte=date_from)
        if date_to is not None:
            qs = qs.filter(date__lte=date_to)

        if granularity == "day":
            return [
                {
                    "period": row.date,
                    "orders_count": row.orders_count,
                    "units_sold": row.units_sold,
                    "revenue": row.revenue,
                }
                for row in qs.order_by("date")
            ]

        trunc_fn = TruncWeek("date") if granularity == "week" else TruncMonth("date")
        aggregated = (
            qs.annotate(period=trunc_fn)
            .values("period")
            .annotate(
                orders_count=Sum("orders_count"),
                units_sold=Sum("units_sold"),
                revenue=Sum("revenue"),
            )
            .order_by("period")
        )
        return [
            {
                "period": entry["period"],
                "orders_count": entry["orders_count"] or 0,
                "units_sold": entry["units_sold"] or 0,
                "revenue": entry["revenue"] or Decimal("0.00"),
            }
            for entry in aggregated
        ]

    @staticmethod
    def get_top_skus(*, vendor: Vendor, limit: int = 20) -> list[VendorTopSKU]:
        safe_limit = max(1, min(limit, 20))
        return list(
            VendorTopSKU.objects.select_related("vendor", "sku", "sku__product")
            .filter(vendor_id=vendor.id)
            .order_by("rank")[:safe_limit]
        )

    @staticmethod
    def parse_period_days(period: str) -> int:
        match = _PERIOD_PATTERN.match(period.strip().lower())
        if not match:
            raise ValidationError(
                {"period": "Неверный формат периода. Используйте '<N>d', например: 7d, 30d, 90d."}
            )
        days = int(match.group(1))
        if days < 1 or days > 365:
            raise ValidationError({"period": "Период должен быть в диапазоне от 1d до 365d."})
        return days

    @classmethod
    def get_timeseries(
        cls,
        *,
        vendor: Vendor,
        metric: str = "revenue",
        period: str = "30d",
    ) -> dict[str, Any]:
        days = cls.parse_period_days(period)
        today = timezone.now().date()
        start_date = today - timedelta(days=days - 1)

        rows = (
            VendorSalesDaily.objects.select_related("vendor")
            .filter(vendor_id=vendor.id, date__gte=start_date, date__lte=today)
            .order_by("date")
        )
        by_date = {row.date: row for row in rows}

        points: list[dict[str, Any]] = []
        cursor_date = start_date
        while cursor_date <= today:
            row = by_date.get(cursor_date)
            if metric == "revenue":
                value: Decimal | int = row.revenue if row is not None else Decimal("0.00")
            else:
                value = row.units_sold if row is not None else 0

            points.append({"date": cursor_date, "value": value})
            cursor_date += timedelta(days=1)

        return {
            "metric": metric,
            "period": f"{days}d",
            "from_date": start_date,
            "to_date": today,
            "points": points,
        }