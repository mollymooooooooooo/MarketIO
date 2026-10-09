
from typing import Any
from urllib.parse import parse_qs

import structlog
from channels.db import database_sync_to_async
from channels.middleware import BaseMiddleware
from django.contrib.auth.models import AnonymousUser
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import AccessToken

from apps.users.models import User

logger = structlog.get_logger("apps.notifications.ws")


@database_sync_to_async
def authenticate_jwt_token(raw_token: str) -> User | None:
    token_str = raw_token.strip()
    if not token_str:
        return None
    try:
        access_token = AccessToken(token_str)
        user_id = access_token.get("user_id")
        if user_id is None:
            return None
        return User.objects.filter(pk=user_id, is_active=True).first()
    except TokenError:
        return None


class JWTAuthMiddleware(BaseMiddleware):

    async def __call__(self, scope: dict[str, Any], receive: Any, send: Any) -> Any:
        query_bytes = scope.get("query_string", b"")
        query_params = parse_qs(query_bytes.decode("utf-8"))
        token_list = query_params.get("token")

        scope["jwt_auth_error"] = False

        if token_list and token_list[0]:
            user = await authenticate_jwt_token(token_list[0])
            if user is not None:
                scope["user"] = user
            else:
                scope["user"] = AnonymousUser()
                scope["jwt_auth_error"] = True
                logger.warning("ws_handshake_invalid_jwt")
        else:
            scope["user"] = AnonymousUser()

        return await super().__call__(scope, receive, send)