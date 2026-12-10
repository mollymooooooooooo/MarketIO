
from datetime import timedelta
from decimal import Decimal

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from apps.analytics.services import AnalyticsService
from apps.catalog.models import SKU, Category, Product
from apps.catalog.services.embeddings import upsert_product_embedding
from apps.catalog.tasks import rebuild_all_product_embeddings
from apps.notifications.models import Notification
from apps.orders.models import Order, OrderItem
from apps.reviews.models import Review
from apps.users.models import User
from apps.vendors.models import Vendor


DEMO_PASSWORD = "DemoPass123!"


def _pick_completed_order_status() -> str:
    for candidate in ("DELIVERED", "COMPLETED", "PAID"):
        if hasattr(Order.Status, candidate):
            return getattr(Order.Status, candidate)
    return Order.Status.PENDING


def _pick_paid_order_status() -> str:
    for candidate in ("PAID", "DELIVERED", "PENDING"):
        if hasattr(Order.Status, candidate):
            return getattr(Order.Status, candidate)
    return Order.Status.PENDING


class Command(BaseCommand):
    help = "Наполняет базу данных демо-данными: пользователи, продавцы, каталог, заказы, отзывы и аналитика."

    def add_arguments(self, parser) -> None:
        parser.add_argument(
            "--sync-embeddings",
            action="store_true",
            help="Синхронно рассчитать pgvector-эмбеддинги прямо в команде (иначе отправляются в Celery).",
        )

    def handle(self, *args, **options) -> None:
        sync_embeddings: bool = options["sync_embeddings"]

        with transaction.atomic():
            admin_user = self._create_user(
                email="admin@marketio.local",
                first_name="Админ",
                last_name="Платформы",
                role=getattr(User.Role, "ADMIN", User.Role.CUSTOMER),
                is_staff=True,
                is_superuser=True,
            )
            buyer = self._create_user(
                email="buyer@marketio.local",
                first_name="Алексей",
                last_name="Смирнов",
                role=User.Role.CUSTOMER,
            )
            vendor_user_1 = self._create_user(
                email="vendor@marketio.local",
                first_name="Мария",
                last_name="Соколова",
                role=User.Role.VENDOR,
            )
            vendor_user_2 = self._create_user(
                email="homevendor@marketio.local",
                first_name="Дмитрий",
                last_name="Орлов",
                role=User.Role.VENDOR,
            )

            vendor_tech, _ = Vendor.objects.update_or_create(
                slug="techno-mir",
                defaults={
                    "owner": vendor_user_1,
                    "name": "ТехноМир",
                    "description": "Электроника, аудиотехника и гаджеты для работы и отдыха.",
                    "verification_status": Vendor.VerificationStatus.APPROVED,
                },
            )
            vendor_home, _ = Vendor.objects.update_or_create(
                slug="cozy-home",
                defaults={
                    "owner": vendor_user_2,
                    "name": "Уютный Дом",
                    "description": "Посуда, освещение и аксессуары для дома и кухни.",
                    "verification_status": Vendor.VerificationStatus.APPROVED,
                },
            )

            categories_data = [
                ("electronics", "Электроника", "Наушники, клавиатуры, умные гаджеты"),
                ("accessories", "Аксессуары", "Зарядные устройства, рюкзаки, подставки"),
                ("home-kitchen", "Дом и кухня", "Техника и посуда для дома"),
                ("sport", "Спорт и отдых", "Фитнес-аксессуары и товары для активного отдыха"),
            ]
            categories: dict[str, Category] = {}
            for slug, name, desc in categories_data:
                cat, _ = Category.objects.update_or_create(
                    slug=slug,
                    defaults={"name": name, "description": desc, "parent": None},
                )
                categories[slug] = cat

            products_spec = [
                {
                    "slug": "wireless-anc-headphones",
                    "name": "Беспроводные наушники SoundPro ANC",
                    "description": "Полноразмерные Bluetooth-наушники с активным шумоподавлением, до 40 часов работы, USB-C.",
                    "image_url": "https://images.unsplash.com/photo-1505740420928-5e560c06d30e?auto=format&fit=crop&w=600&q=80",
                    "category": categories["electronics"],
                    "vendor": vendor_tech,
                    "skus": [
                        ("SP-ANC-BLK", Decimal("8990.00"), 18),
                        ("SP-ANC-SLV", Decimal("9490.00"), 10),
                    ],
                },
                {
                    "slug": "mechanical-keyboard-75",
                    "name": "Механическая клавиатура KeyCraft 75%",
                    "description": "Компактная механическая клавиатура с подсветкой RGB, горячей заменой свитчей и подключением по Bluetooth.",
                    "image_url": "https://images.unsplash.com/photo-1587829741301-dc798b83add3?auto=format&fit=crop&w=600&q=80",
                    "category": categories["electronics"],
                    "vendor": vendor_tech,
                    "skus": [
                        ("KC-75-RED", Decimal("6490.00"), 12),
                        ("KC-75-BRN", Decimal("6790.00"), 8),
                    ],
                },
                {
                    "slug": "gan-charger-100w",
                    "name": "Зарядное устройство GaN 100W USB-C",
                    "description": "Компактный адаптер быстрой зарядки на 4 порта для ноутбука, смартфона и планшета.",
                    "image_url": "https://images.unsplash.com/photo-1583863788434-e58a36330cf0?auto=format&fit=crop&w=600&q=80",
                    "category": categories["accessories"],
                    "vendor": vendor_tech,
                    "skus": [("GAN-100W-BLK", Decimal("3290.00"), 35)],
                },
                {
                    "slug": "ergonomic-laptop-stand",
                    "name": "Алюминиевая подставка для ноутбука",
                    "description": "Складная эргономичная подставка с регулировкой угла наклона для ноутбуков 13–17 дюймов.",
                    "image_url": "https://images.unsplash.com/photo-1527864550417-7fd91fc51a46?auto=format&fit=crop&w=600&q=80",
                    "category": categories["accessories"],
                    "vendor": vendor_tech,
                    "skus": [("STAND-ALU-01", Decimal("2190.00"), 24)],
                },
                {
                    "slug": "smart-desk-lamp",
                    "name": "Умная настольная LED-лампа",
                    "description": "Настольный светильник с регулировкой яркости и цветовой температуры для рабочего стола.",
                    "image_url": "https://images.unsplash.com/photo-1507473885765-e6ed057f782c?auto=format&fit=crop&w=600&q=80",
                    "category": categories["home-kitchen"],
                    "vendor": vendor_home,
                    "skus": [("LAMP-LED-WHT", Decimal("2890.00"), 20)],
                },
                {
                    "slug": "pour-over-kettle",
                    "name": "Чайник с термометром для кофе 800 мл",
                    "description": "Стальной чайник с тонким носиком для альтернативного заваривания кофе и чая.",
                    "image_url": "https://images.unsplash.com/photo-1517668808822-9ebb02f2a0e6?auto=format&fit=crop&w=600&q=80",
                    "category": categories["home-kitchen"],
                    "vendor": vendor_home,
                    "skus": [("KETTLE-800-BLK", Decimal("3590.00"), 15)],
                },
                {
                    "slug": "thermal-bottle-750",
                    "name": "Термобутылка из стали 750 мл",
                    "description": "Вакуумная бутылка для спорта и путешествий, держит холод 24 часа и тепло 12 часов.",
                    "image_url": "https://images.unsplash.com/photo-1602143407151-7111542de6e8?auto=format&fit=crop&w=600&q=80",
                    "category": categories["sport"],
                    "vendor": vendor_home,
                    "skus": [
                        ("BTL-750-GRN", Decimal("1790.00"), 30),
                        ("BTL-750-BLK", Decimal("1790.00"), 25),
                    ],
                },
                {
                    "slug": "fitness-yoga-mat",
                    "name": "Коврик для йоги и фитнеса 6 мм",
                    "description": "Нескользящий износостойкий коврик для домашних тренировок и растяжки с ремнём для переноски.",
                    "image_url": "https://images.unsplash.com/photo-1601925260368-ae2f83cf8b7f?auto=format&fit=crop&w=600&q=80",
                    "category": categories["sport"],
                    "vendor": vendor_home,
                    "skus": [("MAT-6MM-NVY", Decimal("2490.00"), 22)],
                },
            ]

            created_products: dict[str, Product] = {}
            created_skus: dict[str, SKU] = {}

            for item in products_spec:
                product, _ = Product.objects.update_or_create(
                    slug=item["slug"],
                    defaults={
                        "name": item["name"],
                        "description": item["description"],
                        "image_url": item["image_url"],
                        "category": item["category"],
                        "vendor": item["vendor"],
                        "is_active": True,
                    },
                )
                created_products[item["slug"]] = product

                for sku_code, price, stock in item["skus"]:
                    sku, _ = SKU.objects.update_or_create(
                        sku_code=sku_code,
                        defaults={
                            "product": product,
                            "price": price,
                            "stock": stock,
                            "is_active": True,
                        },
                    )
                    created_skus[sku_code] = sku

            if not Order.objects.filter(user=buyer).exists():
                completed_status = _pick_completed_order_status()
                paid_status = _pick_paid_order_status()
                now = timezone.now()

                demo_orders = [
                    (
                        10,
                        completed_status,
                        [("SP-ANC-BLK", 1), ("GAN-100W-BLK", 1)],
                    ),
                    (
                        6,
                        completed_status,
                        [("KC-75-RED", 1), ("STAND-ALU-01", 1)],
                    ),
                    (
                        3,
                        completed_status,
                        [("LAMP-LED-WHT", 2), ("KETTLE-800-BLK", 1)],
                    ),
                    (
                        1,
                        paid_status,
                        [("BTL-750-GRN", 2), ("MAT-6MM-NVY", 1)],
                    ),
                ]

                for days_ago, status, lines in demo_orders:
                    total = sum(created_skus[code].price * qty for code, qty in lines)
                    order = Order.objects.create(
                        user=buyer,
                        status=status,
                        total_amount=total,
                        shipping_address={
                            "full_name": "Алексей Смирнов",
                            "phone": "+79991234567",
                            "city": "Москва",
                            "street": "ул. Тверская, д. 12",
                        },
                    )
                    for code, qty in lines:
                        sku = created_skus[code]
                        OrderItem.objects.create(
                            order=order,
                            sku=sku,
                            quantity=qty,
                            unit_price=sku.price,
                            product_name_snapshot=sku.product.name,
                        )
                    if hasattr(Order, "created_at"):
                        Order.objects.filter(pk=order.pk).update(
                            created_at=now - timedelta(days=days_ago)
                        )

                Notification.objects.create(
                    user=buyer,
                    type=Notification.Type.ORDER_STATUS,
                    payload={"message": "Ваш заказ оплачен и передан в сборку", "status": str(paid_status)},
                    is_read=False,
                )
                Notification.objects.create(
                    user=vendor_user_1,
                    type=Notification.Type.ORDER_STATUS,
                    payload={"message": "Поступил новый оплаченный заказ в магазине ТехноМир"},
                    is_read=False,
                )

            reviews_data = [
                ("wireless-anc-headphones", 5, "Отличное шумоподавление и долго держат заряд."),
                ("mechanical-keyboard-75", 5, "Приятный ход клавиш, компактная, удобно носить с собой."),
                ("smart-desk-lamp", 4, "Хороший мягкий свет, но кабель мог бы быть подлиннее."),
                ("pour-over-kettle", 5, "Точно держит температуру, проливать кофе одно удовольствие."),
            ]
            for slug, rating, text in reviews_data:
                Review.objects.update_or_create(
                    product=created_products[slug],
                    user=buyer,
                    defaults={"rating": rating, "text": text},
                )

        try:
            AnalyticsService.refresh_materialized_views(concurrently=True)
            self.stdout.write(self.style.SUCCESS("Materialized views аналитики обновлены."))
        except Exception:
            try:
                AnalyticsService.refresh_materialized_views(concurrently=False)
                self.stdout.write(self.style.SUCCESS("Materialized views аналитики обновлены (non-concurrent)."))
            except Exception as exc:
                self.stdout.write(self.style.WARNING(f"Не удалось обновить аналитику: {exc}"))

        if sync_embeddings:
            for product in created_products.values():
                upsert_product_embedding(product.id)
            self.stdout.write(self.style.SUCCESS("Эмбеддинги товаров рассчитаны синхронно."))
        else:
            try:
                rebuild_all_product_embeddings.delay()
                self.stdout.write(
                    self.style.SUCCESS("Пересчёт эмбеддингов отправлен в очередь Celery.")
                )
            except Exception as exc:
                self.stdout.write(
                    self.style.WARNING(
                        f"Celery недоступен ({exc}). Запустите с --sync-embeddings для расчёта локально."
                    )
                )

        self.stdout.write(
            self.style.SUCCESS(
                "\nДемо-данные успешно загружены!\n"
                f"  Админ:      {admin_user.email} / {DEMO_PASSWORD}\n"
                f"  Покупатель: {buyer.email} / {DEMO_PASSWORD}\n"
                f"  Продавец 1: {vendor_user_1.email} / {DEMO_PASSWORD} (ТехноМир)\n"
                f"  Продавец 2: {vendor_user_2.email} / {DEMO_PASSWORD} (Уютный Дом)\n"
            )
        )

    @staticmethod
    def _create_user(
        email: str,
        first_name: str,
        last_name: str,
        role: str,
        is_staff: bool = False,
        is_superuser: bool = False,
    ) -> User:
        user, created = User.objects.get_or_create(
            email=email,
            defaults={
                "first_name": first_name,
                "last_name": last_name,
                "role": role,
                "is_active": True,
                "is_staff": is_staff,
                "is_superuser": is_superuser,
            },
        )
        if created:
            user.set_password(DEMO_PASSWORD)
            user.save(update_fields=["password"])
        return user