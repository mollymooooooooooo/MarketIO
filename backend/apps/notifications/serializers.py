
from rest_framework import serializers

from apps.notifications.models import Notification


class NotificationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Notification
        fields = ("id", "type", "payload", "is_read", "created_at")
        read_only_fields = fields


class MarkAllReadResponseSerializer(serializers.Serializer):
    updated_count = serializers.IntegerField()


class UnreadCountResponseSerializer(serializers.Serializer):
    unread_count = serializers.IntegerField()