
from decimal import Decimal

import factory
from factory.django import DjangoModelFactory

from apps.carts.models import Cart, CartItem
from apps.catalog.models import (
    SKU,
    Category,
    Product,
    ProductAttribute,
    ProductAttributeValue,
)
from apps.notifications.models import Notification
from apps.orders.models import Order, OrderItem
from apps.reviews.models import Review
from apps.users.models import User
from apps.vendors.models import Vendor


class UserFactory(DjangoModelFactory):
    class Meta:
        model = User
        skip_postgeneration_save = True

    email = factory.Sequence(lambda n: f"user{n}@example.com")
    first_name = factory.Faker("first_name")
    last_name = factory.Faker("last_name")
    role = User.Role.CUSTOMER
    is_active = True

    @factory.post_generation
    def password(self, create: bool, extracted: str | None, **kwargs) -> None:
        raw_password = extracted or "StrongPass123!"
        self.set_password(raw_password)
        if create:
            self.save(update_fields=["password"])


class VendorFactory(DjangoModelFactory):
    class Meta:
        model = Vendor

    owner = factory.SubFactory(UserFactory, role=User.Role.VENDOR)
    name = factory.Sequence(lambda n: f"Магазин #{n}")
    slug = factory.Sequence(lambda n: f"shop-{n}")
    description = "Проверенный продавец маркетплейса"
    verification_status = Vendor.VerificationStatus.APPROVED


class CategoryFactory(DjangoModelFactory):
    class Meta:
        model = Category

    name = factory.Sequence(lambda n: f"Категория {n}")
    slug = factory.Sequence(lambda n: f"category-{n}")
    parent = None
    description = ""


class ProductAttributeFactory(DjangoModelFactory):
    class Meta:
        model = ProductAttribute

    name = factory.Sequence(lambda n: f"Атрибут {n}")
    slug = factory.Sequence(lambda n: f"attr-{n}")


class ProductAttributeValueFactory(DjangoModelFactory):
    class Meta:
        model = ProductAttributeValue

    attribute = factory.SubFactory(ProductAttributeFactory)
    value = factory.Sequence(lambda n: f"Значение {n}")


class ProductFactory(DjangoModelFactory):
    class Meta:
        model = Product

    name = factory.Sequence(lambda n: f"Товар #{n}")
    slug = factory.Sequence(lambda n: f"product-{n}")
    description = "Качественный товар для повседневного использования"
    category = factory.SubFactory(CategoryFactory)
    vendor = factory.SubFactory(VendorFactory)
    is_active = True


class SKUFactory(DjangoModelFactory):
    class Meta:
        model = SKU

    product = factory.SubFactory(ProductFactory)
    sku_code = factory.Sequence(lambda n: f"SKU-CODE-{n:05d}")
    price = Decimal("2500.00")
    stock = 15
    is_active = True


class CartFactory(DjangoModelFactory):
    class Meta:
        model = Cart

    user = factory.SubFactory(UserFactory)
    session_key = None


class CartItemFactory(DjangoModelFactory):
    class Meta:
        model = CartItem

    cart = factory.SubFactory(CartFactory)
    sku = factory.SubFactory(SKUFactory)
    quantity = 1


class OrderFactory(DjangoModelFactory):
    class Meta:
        model = Order

    user = factory.SubFactory(UserFactory)
    status = Order.Status.PENDING
    total_amount = Decimal("2500.00")
    shipping_address = factory.LazyFunction(
        lambda: {
            "full_name": "Иван Иванов",
            "phone": "+79990001122",
            "city": "Москва",
            "street": "ул. Арбат, д. 1",
        }
    )


class OrderItemFactory(DjangoModelFactory):
    class Meta:
        model = OrderItem

    order = factory.SubFactory(OrderFactory)
    sku = factory.SubFactory(SKUFactory)
    quantity = 1
    unit_price = Decimal("2500.00")
    product_name_snapshot = "Снапшот товара"


class ReviewFactory(DjangoModelFactory):
    class Meta:
        model = Review

    product = factory.SubFactory(ProductFactory)
    user = factory.SubFactory(UserFactory)
    rating = 5
    text = "Отличное качество!"


class NotificationFactory(DjangoModelFactory):
    class Meta:
        model = Notification

    user = factory.SubFactory(UserFactory)
    type = Notification.Type.ORDER_STATUS
    payload = factory.LazyFunction(lambda: {"order_id": 1, "status": "paid"})
    is_read = False