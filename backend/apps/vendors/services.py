
import structlog
from django.db import IntegrityError, transaction
from django.utils.text import slugify
from rest_framework.exceptions import ValidationError

from apps.users.models import User
from apps.vendors.models import Vendor

from apps.notifications.models import Notification
from apps.notifications.services import notify_admins, notify_user

logger = structlog.get_logger("apps.vendors")

_CYRILLIC_TO_LATIN: dict[str, str] = {
    "а": "a", "б": "b", "в": "v", "г": "g", "д": "d", "е": "e", "ё": "yo",
    "ж": "zh", "з": "z", "и": "i", "й": "y", "к": "k", "л": "l", "м": "m",
    "н": "n", "о": "o", "п": "p", "р": "r", "с": "s", "т": "t", "у": "u",
    "ф": "f", "х": "h", "ц": "ts", "ч": "ch", "ш": "sh", "щ": "shch",
    "ъ": "", "ы": "y", "ь": "", "э": "e", "ю": "yu", "я": "ya",
}


def transliterate_slug(value: str, fallback: str = "vendor") -> str:
    transliterated = "".join(_CYRILLIC_TO_LATIN.get(ch, ch) for ch in value.lower())
    result = slugify(transliterated)
    return result or fallback


def build_unique_vendor_slug(raw_value: str, *, exclude_pk: int | None = None) -> str:
    base_slug = transliterate_slug(raw_value)
    candidate = base_slug
    counter = 2

    queryset = Vendor.objects.all()
    if exclude_pk is not None:
        queryset = queryset.exclude(pk=exclude_pk)

    while queryset.filter(slug=candidate).exists():
        candidate = f"{base_slug}-{counter}"
        counter += 1
    return candidate


class VendorService:

    @staticmethod
    @transaction.atomic
    def create_vendor(
        *,
        owner: User,
        name: str,
        description: str = "",
        slug: str | None = None,
    ) -> Vendor:
        locked_owner = User.objects.select_for_update().get(pk=owner.pk)

        if Vendor.objects.filter(owner_id=locked_owner.pk).exists():
            raise ValidationError({"owner": "У пользователя уже есть профиль продавца."})

        clean_name = name.strip()
        resolved_slug = (
            transliterate_slug(slug) if slug and slug.strip() else build_unique_vendor_slug(clean_name)
        )

        try:
            vendor = Vendor.objects.create(
                owner=locked_owner,
                name=clean_name,
                slug=resolved_slug,
                description=description.strip(),
                verification_status=Vendor.VerificationStatus.PENDING,
            )
        except IntegrityError as exc:
            raise ValidationError(
                {"name": "Магазин с таким названием или slug уже существует."}
            ) from exc

        if locked_owner.role == User.Role.CUSTOMER:
            locked_owner.role = User.Role.VENDOR
            locked_owner.save(update_fields=["role"])

        logger.info(
            "vendor_created",
            vendor_id=vendor.id,
            owner_id=locked_owner.id,
            slug=vendor.slug,
            status=vendor.verification_status,
        )

        

        vendor_payload = {
            "vendor_id": vendor.id,
            "vendor_name": vendor.name,
            "vendor_slug": vendor.slug,
            "owner_email": locked_owner.email,
        }
        transaction.on_commit(
            lambda: notify_admins(
                type=Notification.Type.VENDOR_APPLICATION,
                payload=vendor_payload,
            )
        )

        return vendor

    @staticmethod
    @transaction.atomic
    def update_vendor(
        *,
        vendor: Vendor,
        name: str | None = None,
        description: str | None = None,
        slug: str | None = None,
    ) -> Vendor:
        locked_vendor = Vendor.objects.select_for_update().get(pk=vendor.pk)
        updated_fields: list[str] = []

        if name is not None:
            locked_vendor.name = name.strip()
            updated_fields.append("name")

        if description is not None:
            locked_vendor.description = description.strip()
            updated_fields.append("description")

        if slug is not None and slug.strip():
            locked_vendor.slug = transliterate_slug(slug)
            updated_fields.append("slug")

        if updated_fields:
            updated_fields.append("updated_at")
            try:
                locked_vendor.save(update_fields=updated_fields)
            except IntegrityError as exc:
                raise ValidationError(
                    {"name": "Магазин с таким названием или slug уже существует."}
                ) from exc

            logger.info(
                "vendor_updated",
                vendor_id=locked_vendor.id,
                fields=updated_fields,
            )

        return locked_vendor

    @staticmethod
    @transaction.atomic
    def delete_vendor(*, vendor: Vendor) -> None:
        locked_vendor = Vendor.objects.select_for_update().select_related("owner").get(pk=vendor.pk)
        owner = locked_vendor.owner
        vendor_id = locked_vendor.id

        locked_vendor.delete()

        if owner.role == User.Role.VENDOR:
            owner.role = User.Role.CUSTOMER
            owner.save(update_fields=["role"])

        logger.info("vendor_deleted", vendor_id=vendor_id, owner_id=owner.id)

    @staticmethod
    @transaction.atomic
    def set_verification_status(
        *,
        vendor: Vendor,
        verification_status: str,
        moderator: User,
    ) -> Vendor:
        allowed_statuses = {
            Vendor.VerificationStatus.APPROVED,
            Vendor.VerificationStatus.REJECTED,
        }
        if verification_status not in allowed_statuses:
            raise ValidationError(
                {"verification_status": "Допустимые статусы решения: approved или rejected."}
            )

        locked_vendor = Vendor.objects.select_for_update().select_related("owner").get(pk=vendor.pk)
        previous_status = locked_vendor.verification_status
        locked_vendor.verification_status = verification_status
        locked_vendor.save(update_fields=["verification_status", "updated_at"])

        if (
            verification_status == Vendor.VerificationStatus.APPROVED
            and locked_vendor.owner.role == User.Role.CUSTOMER
        ):
            locked_vendor.owner.role = User.Role.VENDOR
            locked_vendor.owner.save(update_fields=["role"])

        logger.info(
            "vendor_verification_changed",
            vendor_id=locked_vendor.id,
            previous_status=previous_status,
            new_status=verification_status,
            moderator_id=moderator.id,
        )


        owner_id = locked_vendor.owner_id
        notif_type = (
            Notification.Type.VENDOR_APPROVED
            if verification_status == Vendor.VerificationStatus.APPROVED
            else Notification.Type.VENDOR_REJECTED
        )
        verification_payload = {
            "vendor_id": locked_vendor.id,
            "vendor_name": locked_vendor.name,
            "vendor_slug": locked_vendor.slug,
            "verification_status": verification_status,
        }
        transaction.on_commit(
            lambda: notify_user(
                user_id=owner_id,
                type=notif_type,
                payload=verification_payload,
            )
        )
        
        return locked_vendor