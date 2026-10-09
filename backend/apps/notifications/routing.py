
from django.urls import path

from apps.notifications.consumers import UserNotificationsConsumer

websocket_urlpatterns = [
    path("ws/notifications/", UserNotificationsConsumer.as_asgi()),
]