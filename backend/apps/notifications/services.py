
from typing import Any

import structlog
from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from django.db import transaction
from django.db.models import Q
from rest_framework.exceptions import NotFound

from apps.notifications.models import Notification
from apps.users.models import User

logger = structlog.get_logger("apps.notifications")


def get_user_group_name(user_id: int) -> str:
    return f"user_{user_id}"


def serialize_notification_event(notification: Notification) -> dict[str, Any]:
    return {
        "id": notification.id,
        "type": notification.type,
        "payload": notification.payload,
        "is_read": notification.is_read,
        "created_at": notification.created_at.isoformat(),
    }


def notify_user(user_id: int, type: str, payload: dict[str, Any]) -> Notification:
    notification = Notification.objects.create(
        user_id=user_id,
        type=type,
        payload=payload,
    )

    event_data = serialize_notification_event(notification)
    channel_layer = get_channel_layer()

    if channel_layer is not None:
        group_name = get_user_group_name(user_id)
        try:
            async_to_sync(channel_layer.group_send)(
                group_name,
                {
                    "type": "notification.message",
                    "data": event_data,
                },
            )
        except Exception as exc:
            logger.error(
                "ws_notification_dispatch_failed",
                notification_id=notification.id,
                user_id=user_id,
                group=group_name,
                error=str(exc),
            )
    else:
        logger.warning("ws_channel_layer_not_configured", notification_id=notification.id)

    logger.info(
        "user_notified",
        notification_id=notification.id,
        user_id=user_id,
        notification_type=type,
    )
    return notification


def notify_admins(type: str, payload: dict[str, Any]) -> list[Notification]:
    admin_ids = list(
        User.objects.filter(is_active=True)
        .filter(Q(role=User.Role.ADMIN) | Q(is_superuser=True))
        .values_list("id", flat=True)
    )
    return [notify_user(user_id=admin_id, type=type, payload=payload) for admin_id in admin_ids]


class NotificationService:

    @staticmethod
    @transaction.atomic
    def mark_as_read(*, user: User, notification_id: int) -> Notification:
        notification = (
            Notification.objects.select_for_update()
            .filter(pk=notification_id, user=user)
            .first()
        )
        if notification is None:
            raise NotFound("Уведомление не найдено.")

        if not notification.is_read:
            notification.is_read = True
            notification.save(update_fields=["is_read"])
            logger.info("notification_marked_read", notification_id=notification.id, user_id=user.id)

        return notification

    @staticmethod
    @transaction.atomic
    def mark_all_as_read(*, user: User) -> int:
        updated_count = Notification.objects.filter(user=user, is_read=False).update(is_read=True)
        logger.info("notifications_marked_all_read", user_id=user.id, updated_count=updated_count)
        return updated_count

    @staticmethod
    def get_unread_count(*, user: User) -> int:
        return Notification.objects.filter(user=user, is_read=False).count()