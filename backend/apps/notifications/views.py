
from django.db.models import QuerySet
from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import generics, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.notifications.models import Notification
from apps.notifications.serializers import (
    MarkAllReadResponseSerializer,
    NotificationSerializer,
    UnreadCountResponseSerializer,
)
from apps.notifications.services import NotificationService


class NotificationListView(generics.ListAPIView):

    serializer_class = NotificationSerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = ("is_read", "type")
    ordering = ("-created_at", "-id")

    def get_queryset(self) -> QuerySet[Notification]:
        if getattr(self, "swagger_fake_view", False):
            return Notification.objects.none()
        return Notification.objects.filter(user=self.request.user)

    @extend_schema(
        tags=["Notifications"],
        summary="Список уведомлений текущего пользователя",
        description="Поддерживает фильтрацию по is_read и type, а также стандартную пагинацию.",
        responses={200: NotificationSerializer(many=True)},
    )
    def get(self, request: Request, *args, **kwargs) -> Response:
        return super().get(request, *args, **kwargs)


class NotificationMarkReadView(APIView):

    permission_classes = [IsAuthenticated]

    @extend_schema(
        tags=["Notifications"],
        summary="Пометить уведомление прочитанным",
        request=None,
        responses={
            200: NotificationSerializer,
            404: OpenApiResponse(description="Уведомление не найдено"),
        },
    )
    def post(self, request: Request, pk: int) -> Response:
        notification = NotificationService.mark_as_read(
            user=request.user,
            notification_id=pk,
        )
        return Response(NotificationSerializer(notification).data, status=status.HTTP_200_OK)


class NotificationMarkAllReadView(APIView):

    permission_classes = [IsAuthenticated]

    @extend_schema(
        tags=["Notifications"],
        summary="Пометить все уведомления прочитанными",
        request=None,
        responses={200: MarkAllReadResponseSerializer},
    )
    def post(self, request: Request) -> Response:
        updated_count = NotificationService.mark_all_as_read(user=request.user)
        return Response({"updated_count": updated_count}, status=status.HTTP_200_OK)


class NotificationUnreadCountView(APIView):

    permission_classes = [IsAuthenticated]

    @extend_schema(
        tags=["Notifications"],
        summary="Количество непрочитанных уведомлений",
        responses={200: UnreadCountResponseSerializer},
    )
    def get(self, request: Request) -> Response:
        unread_count = NotificationService.get_unread_count(user=request.user)
        return Response({"unread_count": unread_count}, status=status.HTTP_200_OK)