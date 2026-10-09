
from typing import Any

import structlog
from channels.generic.websocket import AsyncJsonWebsocketConsumer

from apps.notifications.middleware import authenticate_jwt_token
from apps.notifications.services import get_user_group_name

logger = structlog.get_logger("apps.notifications.ws")

WS_CLOSE_UNAUTHORIZED = 4001


class UserNotificationsConsumer(AsyncJsonWebsocketConsumer):

    group_name: str | None = None
    authenticated_user_id: int | None = None

    async def connect(self) -> None:
        self.group_name = None
        self.authenticated_user_id = None

        if self.scope.get("jwt_auth_error"):
            await self.close(code=WS_CLOSE_UNAUTHORIZED)
            return

        user = self.scope.get("user")
        if user is not None and getattr(user, "is_authenticated", False):
            await self._join_user_group(user.id)
            await self.accept()
            await self.send_json(
                {
                    "event": "connected",
                    "user_id": user.id,
                }
            )
            return

        await self.accept()

    async def _join_user_group(self, user_id: int) -> None:
        self.authenticated_user_id = user_id
        self.group_name = get_user_group_name(user_id)
        await self.channel_layer.group_add(self.group_name, self.channel_name)
        logger.info("ws_client_subscribed", user_id=user_id, group=self.group_name)

    async def receive_json(self, content: dict[str, Any], **kwargs: Any) -> None:
        msg_type = content.get("type")

        if self.authenticated_user_id is None:
            if msg_type != "authenticate" or not isinstance(content.get("token"), str):
                await self.send_json(
                    {"event": "error", "detail": "Требуется JWT-аутентификация."}
                )
                await self.close(code=WS_CLOSE_UNAUTHORIZED)
                return

            user = await authenticate_jwt_token(content["token"])
            if user is None:
                await self.send_json(
                    {"event": "error", "detail": "Недействительный или просроченный JWT."}
                )
                await self.close(code=WS_CLOSE_UNAUTHORIZED)
                return

            await self._join_user_group(user.id)
            await self.send_json(
                {
                    "event": "authenticated",
                    "user_id": user.id,
                }
            )
            return

        if msg_type == "ping":
            await self.send_json({"event": "pong"})

    async def disconnect(self, close_code: int) -> None:
        if self.group_name is not None:
            await self.channel_layer.group_discard(self.group_name, self.channel_name)
            logger.info(
                "ws_client_unsubscribed",
                user_id=self.authenticated_user_id,
                group=self.group_name,
                close_code=close_code,
            )

    async def notification_message(self, event: dict[str, Any]) -> None:
        await self.send_json(
            {
                "event": "notification",
                "notification": event["data"],
            }
        )