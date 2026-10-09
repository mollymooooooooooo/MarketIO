
from rest_framework import serializers

from apps.vendors.models import Vendor
from apps.vendors.services import transliterate_slug


class VendorSerializer(serializers.ModelSerializer):

    owner_id = serializers.IntegerField(source="owner.id", read_only=True)
    owner_email = serializers.EmailField(source="owner.email", read_only=True)

    class Meta:
        model = Vendor
        fields = (
            "id",
            "owner_id",
            "owner_email",
            "name",
            "slug",
            "description",
            "verification_status",
            "rating",
            "created_at",
            "updated_at",
        )
        read_only_fields = fields


class VendorCreateSerializer(serializers.Serializer):

    name = serializers.CharField(max_length=255)
    slug = serializers.SlugField(max_length=255, required=False, allow_blank=True)
    description = serializers.CharField(required=False, allow_blank=True, default="")

    def validate_name(self, value: str) -> str:
        clean_name = value.strip()
        if not clean_name:
            raise serializers.ValidationError("Название магазина не может быть пустым.")
        if Vendor.objects.filter(name__iexact=clean_name).exists():
            raise serializers.ValidationError("Магазин с таким названием уже существует.")
        return clean_name

    def validate_slug(self, value: str) -> str:
        if not value.strip():
            return ""
        normalized = transliterate_slug(value)
        if Vendor.objects.filter(slug=normalized).exists():
            raise serializers.ValidationError("Магазин с таким slug уже существует.")
        return normalized


class VendorUpdateSerializer(serializers.Serializer):

    name = serializers.CharField(max_length=255, required=True)
    slug = serializers.SlugField(max_length=255, required=False, allow_blank=True)
    description = serializers.CharField(required=False, allow_blank=True)

    def _current_vendor_pk(self) -> int | None:
        vendor = self.context.get("vendor")
        return vendor.pk if vendor is not None else None

    def validate_name(self, value: str) -> str:
        clean_name = value.strip()
        if not clean_name:
            raise serializers.ValidationError("Название магазина не может быть пустым.")
        qs = Vendor.objects.filter(name__iexact=clean_name)
        if (vendor_pk := self._current_vendor_pk()) is not None:
            qs = qs.exclude(pk=vendor_pk)
        if qs.exists():
            raise serializers.ValidationError("Магазин с таким названием уже существует.")
        return clean_name

    def validate_slug(self, value: str) -> str:
        if not value.strip():
            return ""
        normalized = transliterate_slug(value)
        qs = Vendor.objects.filter(slug=normalized)
        if (vendor_pk := self._current_vendor_pk()) is not None:
            qs = qs.exclude(pk=vendor_pk)
        if qs.exists():
            raise serializers.ValidationError("Магазин с таким slug уже существует.")
        return normalized


class VendorVerifySerializer(serializers.Serializer):

    verification_status = serializers.ChoiceField(
        choices=[
            Vendor.VerificationStatus.APPROVED,
            Vendor.VerificationStatus.REJECTED,
        ]
    )