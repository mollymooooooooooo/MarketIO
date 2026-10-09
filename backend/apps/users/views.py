
from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.serializers import TokenRefreshSerializer
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from apps.users.serializers import (
    CustomTokenObtainPairSerializer,
    LogoutSerializer,
    RegisterResponseSerializer,
    RegisterSerializer,
    UserProfileUpdateSerializer,
    UserSerializer,
)
from apps.users.services import AuthService


class RegisterView(APIView):

    permission_classes = [AllowAny]

    @extend_schema(
        tags=["Auth"],
        summary="Регистрация пользователя",
        description="Создает аккаунт с ролью customer и возвращает пару JWT (access + refresh).",
        request=RegisterSerializer,
        responses={
            201: RegisterResponseSerializer,
            400: OpenApiResponse(description="Ошибка валидации данных"),
        },
    )
    def post(self, request: Request) -> Response:
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        user, tokens = AuthService.register_user(
            email=data["email"],
            password=data["password"],
            first_name=data.get("first_name", ""),
            last_name=data.get("last_name", ""),
        )
        return Response(
            {
                "user": UserSerializer(user).data,
                "access": tokens.access,
                "refresh": tokens.refresh,
            },
            status=status.HTTP_201_CREATED,
        )


class LoginView(TokenObtainPairView):

    permission_classes = [AllowAny]
    serializer_class = CustomTokenObtainPairSerializer

    @extend_schema(
        tags=["Auth"],
        summary="Вход по email и паролю",
        description="Возвращает access/refresh токены и данные текущего пользователя.",
    )
    def post(self, request: Request, *args, **kwargs) -> Response:
        return super().post(request, *args, **kwargs)


class RefreshTokenView(TokenRefreshView):

    permission_classes = [AllowAny]
    serializer_class = TokenRefreshSerializer

    @extend_schema(
        tags=["Auth"],
        summary="Обновление access-токена",
        description="Выдает новый access и новый refresh-токен; прежний refresh попадает в blacklist.",
    )
    def post(self, request: Request, *args, **kwargs) -> Response:
        return super().post(request, *args, **kwargs)


class LogoutView(APIView):

    permission_classes = [IsAuthenticated]

    @extend_schema(
        tags=["Auth"],
        summary="Выход (отзыв refresh-токена)",
        description="Помещает переданный refresh-токен в blacklist SimpleJWT.",
        request=LogoutSerializer,
        responses={
            204: OpenApiResponse(description="Токен успешно отозван"),
            400: OpenApiResponse(description="Невалидный или уже отозванный токен"),
        },
    )
    def post(self, request: Request) -> Response:
        serializer = LogoutSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        AuthService.logout_user(refresh_token=serializer.validated_data["refresh"])
        return Response(status=status.HTTP_204_NO_CONTENT)


class MeView(APIView):

    permission_classes = [IsAuthenticated]

    @extend_schema(
        tags=["Auth"],
        summary="Текущий пользователь",
        responses={200: UserSerializer},
    )
    def get(self, request: Request) -> Response:
        return Response(UserSerializer(request.user).data, status=status.HTTP_200_OK)

    @extend_schema(
        tags=["Auth"],
        summary="Обновить профиль текущего пользователя",
        description="Позволяет изменить first_name и last_name. Изменение email и role запрещено.",
        request=UserProfileUpdateSerializer,
        responses={200: UserSerializer},
    )
    def patch(self, request: Request) -> Response:
        serializer = UserProfileUpdateSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        updated_user = AuthService.update_profile(
            user=request.user,
            first_name=serializer.validated_data.get("first_name"),
            last_name=serializer.validated_data.get("last_name"),
        )
        return Response(UserSerializer(updated_user).data, status=status.HTTP_200_OK)