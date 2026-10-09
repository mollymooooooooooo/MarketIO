
from dataclasses import dataclass

import structlog
from django.db import transaction
from rest_framework.exceptions import ValidationError
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken

from apps.users.models import User

logger = structlog.get_logger("apps.users")


@dataclass(frozen=True)
class AuthTokens:
    access: str
    refresh: str


class AuthService:

    @staticmethod
    def build_tokens_for_user(user: User) -> AuthTokens:
        refresh = RefreshToken.for_user(user)
        refresh["email"] = user.email
        refresh["role"] = user.role
        return AuthTokens(
            access=str(refresh.access_token),
            refresh=str(refresh),
        )

    @classmethod
    @transaction.atomic
    def register_user(
        cls,
        *,
        email: str,
        password: str,
        first_name: str = "",
        last_name: str = "",
    ) -> tuple[User, AuthTokens]:
        normalized_email = email.strip().lower()
        user = User.objects.create_user(
            email=normalized_email,
            password=password,
            first_name=first_name.strip(),
            last_name=last_name.strip(),
            role=User.Role.CUSTOMER,
        )
        tokens = cls.build_tokens_for_user(user)
        logger.info("user_registered", user_id=user.id, email=user.email, role=user.role)
        return user, tokens

    @staticmethod
    def logout_user(*, refresh_token: str) -> None:
        try:
            token = RefreshToken(refresh_token)
            token.blacklist()
        except TokenError as exc:
            logger.warning("logout_invalid_token", error=str(exc))
            raise ValidationError({"refresh": "Недействительный или уже отозванный refresh-токен."}) from exc

        logger.info("user_logged_out", jti=str(token.get("jti", "")))

    @staticmethod
    @transaction.atomic
    def update_profile(
        *,
        user: User,
        first_name: str | None = None,
        last_name: str | None = None,
    ) -> User:
        updated_fields: list[str] = []

        if first_name is not None:
            user.first_name = first_name.strip()
            updated_fields.append("first_name")

        if last_name is not None:
            user.last_name = last_name.strip()
            updated_fields.append("last_name")

        if updated_fields:
            user.save(update_fields=updated_fields)
            logger.info("user_profile_updated", user_id=user.id, fields=updated_fields)

        return user