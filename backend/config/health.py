
from typing import Any

import structlog
from django.core.cache import cache
from django.db import connection
from drf_spectacular.utils import extend_schema
from rest_framework import serializers, status
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

logger = structlog.get_logger("apps.health")


class HealthComponentsSerializer(serializers.Serializer):
    database = serializers.CharField()
    pgvector = serializers.CharField()
    redis = serializers.CharField()


class HealthResponseSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=["ok", "degraded"])
    components = HealthComponentsSerializer()


class HealthCheckView(APIView):

    permission_classes = [AllowAny]
    throttle_classes: list[type] = []

    @extend_schema(
        tags=["System"],
        summary="Проверка состояния сервисов",
        description="Проверяет подключение к PostgreSQL, доступность расширения pgvector и отклик Redis.",
        responses={200: HealthResponseSerializer, 503: HealthResponseSerializer},
    )
    def get(self, request: Request) -> Response:
        components: dict[str, Any] = {
            "database": "error",
            "pgvector": "error",
            "redis": "error",
        }
        healthy = True

        try:
            with connection.cursor() as cursor:
                cursor.execute("SELECT 1;")
                components["database"] = "ok"

                cursor.execute(
                    "SELECT EXISTS (SELECT 1 FROM pg_extension WHERE extname = 'vector');"
                )
                is_enabled = bool(cursor.fetchone()[0])
                if is_enabled:
                    components["pgvector"] = "enabled"
                else:
                    cursor.execute(
                        "SELECT EXISTS (SELECT 1 FROM pg_available_extensions WHERE name = 'vector');"
                    )
                    is_available = bool(cursor.fetchone()[0])
                    if is_available:
                        components["pgvector"] = "available"
                    else:
                        components["pgvector"] = "missing"
                        healthy = False
        except Exception as exc:
            logger.error("health_check_database_failed", error=str(exc))
            healthy = False

        try:
            cache.set("health_check_ping", "pong", timeout=5)
            if cache.get("health_check_ping") == "pong":
                components["redis"] = "ok"
            else:
                components["redis"] = "mismatch"
                healthy = False
        except Exception as exc:
            logger.error("health_check_redis_failed", error=str(exc))
            healthy = False

        payload = {
            "status": "ok" if healthy else "degraded",
            "components": components,
        }
        http_status = status.HTTP_200_OK if healthy else status.HTTP_503_SERVICE_UNAVAILABLE
        return Response(payload, status=http_status)