
from drf_spectacular.utils import OpenApiParameter, OpenApiResponse, extend_schema
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from apps.analytics.serializers import (
    AnalyticsRefreshResponseSerializer,
    SalesQuerySerializer,
    TimeseriesQuerySerializer,
    TimeseriesResponseSerializer,
    TopSKUsQuerySerializer,
    VendorSalesResponseSerializer,
    VendorSummarySerializer,
    VendorTopSKUSerializer,
)
from apps.analytics.services import AnalyticsService
from apps.analytics.tasks import refresh_analytics
from apps.vendors.permissions import IsVendor


class VendorSummaryAnalyticsView(APIView):

    permission_classes = [IsAuthenticated, IsVendor]

    @extend_schema(
        tags=["Vendor Analytics"],
        summary="Сводка KPI продавца",
        description="Возвращает выручку, число заказов, средний чек и конверсию из mv_vendor_summary.",
        responses={200: VendorSummarySerializer},
    )
    def get(self, request: Request) -> Response:
        vendor = AnalyticsService.get_vendor_for_user(request.user)
        summary = AnalyticsService.get_summary(vendor=vendor)
        return Response(VendorSummarySerializer(summary).data, status=status.HTTP_200_OK)


class VendorSalesAnalyticsView(APIView):

    permission_classes = [IsAuthenticated, IsVendor]

    @extend_schema(
        tags=["Vendor Analytics"],
        summary="Продажи продавца по периодам",
        parameters=[
            OpenApiParameter(name="from", type=str, required=False, description="Начальная дата (YYYY-MM-DD)"),
            OpenApiParameter(name="to", type=str, required=False, description="Конечная дата (YYYY-MM-DD)"),
            OpenApiParameter(
                name="granularity",
                type=str,
                required=False,
                enum=["day", "week", "month"],
                description="Гранулярность агрегации (по умолчанию day).",
            ),
        ],
        responses={200: VendorSalesResponseSerializer},
    )
    def get(self, request: Request) -> Response:
        query_serializer = SalesQuerySerializer(
            data={
                "from_date": request.query_params.get("from") or None,
                "to_date": request.query_params.get("to") or None,
                "granularity": request.query_params.get("granularity", "day"),
            }
        )
        query_serializer.is_valid(raise_exception=True)
        params = query_serializer.validated_data

        vendor = AnalyticsService.get_vendor_for_user(request.user)
        rows = AnalyticsService.get_sales(
            vendor=vendor,
            date_from=params.get("from_date"),
            date_to=params.get("to_date"),
            granularity=params["granularity"],
        )
        payload = {
            "granularity": params["granularity"],
            "results": rows,
        }
        return Response(VendorSalesResponseSerializer(payload).data, status=status.HTTP_200_OK)


class VendorTopSKUsAnalyticsView(APIView):

    permission_classes = [IsAuthenticated, IsVendor]

    @extend_schema(
        tags=["Vendor Analytics"],
        summary="Топ SKU продавца",
        parameters=[
            OpenApiParameter(
                name="limit",
                type=int,
                required=False,
                description="Количество позиций (от 1 до 20, по умолчанию 20).",
            )
        ],
        responses={200: VendorTopSKUSerializer(many=True)},
    )
    def get(self, request: Request) -> Response:
        query_serializer = TopSKUsQuerySerializer(
            data={"limit": request.query_params.get("limit", 20)}
        )
        query_serializer.is_valid(raise_exception=True)

        vendor = AnalyticsService.get_vendor_for_user(request.user)
        top_skus = AnalyticsService.get_top_skus(
            vendor=vendor,
            limit=query_serializer.validated_data["limit"],
        )
        return Response(VendorTopSKUSerializer(top_skus, many=True).data, status=status.HTTP_200_OK)


class VendorTimeseriesAnalyticsView(APIView):

    permission_classes = [IsAuthenticated, IsVendor]

    @extend_schema(
        tags=["Vendor Analytics"],
        summary="Временной ряд продаж для графиков",
        parameters=[
            OpenApiParameter(
                name="metric",
                type=str,
                required=False,
                enum=["revenue", "units"],
                description="Метрика: revenue (выручка) или units (проданные единицы).",
            ),
            OpenApiParameter(
                name="period",
                type=str,
                required=False,
                description="Период в днях: 7d, 30d, 90d (по умолчанию 30d).",
            ),
        ],
        responses={200: TimeseriesResponseSerializer},
    )
    def get(self, request: Request) -> Response:
        query_serializer = TimeseriesQuerySerializer(
            data={
                "metric": request.query_params.get("metric", "revenue"),
                "period": request.query_params.get("period", "30d"),
            }
        )
        query_serializer.is_valid(raise_exception=True)
        params = query_serializer.validated_data

        vendor = AnalyticsService.get_vendor_for_user(request.user)
        series = AnalyticsService.get_timeseries(
            vendor=vendor,
            metric=params["metric"],
            period=params["period"],
        )
        return Response(TimeseriesResponseSerializer(series).data, status=status.HTTP_200_OK)


class VendorAnalyticsRefreshView(APIView):

    permission_classes = [IsAuthenticated, IsVendor]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "analytics_refresh"

    @extend_schema(
        tags=["Vendor Analytics"],
        summary="Запустить обновление аналитики (не чаще 1 раза в минуту)",
        description=(
            "Ставит фоновую Celery-задачу REFRESH MATERIALIZED VIEW CONCURRENTLY. "
            "Ограничение скорости: 1 запрос в минуту на продавца."
        ),
        request=None,
        responses={
            202: AnalyticsRefreshResponseSerializer,
            429: OpenApiResponse(description="Превышен лимит частоты запросов (1/min)"),
        },
    )
    def post(self, request: Request) -> Response:
        AnalyticsService.get_vendor_for_user(request.user)
        async_result = refresh_analytics.delay()
        return Response(
            {
                "status": "queued",
                "task_id": str(async_result.id),
                "detail": "Задача обновления аналитических представлений поставлена в очередь.",
            },
            status=status.HTTP_202_ACCEPTED,
        )