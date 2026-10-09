
import structlog
from django.db import transaction
from rest_framework.exceptions import PermissionDenied, ValidationError

from apps.orders.models import Order
from apps.orders.services import OrderService
from apps.payments.models import Payment
from apps.users.models import User

logger = structlog.get_logger("apps.payments")


class PaymentService:

    @staticmethod
    @transaction.atomic
    def process_order_payment(
        *,
        order_id: int,
        user: User,
        provider: str = "mock_gateway",
        simulate_failure: bool = False,
    ) -> Payment:
        order = Order.objects.select_for_update().filter(pk=order_id).first()
        if order is None:
            raise ValidationError({"order_id": "Заказ не найден."})

        if order.user_id != user.id and not getattr(user, "is_admin_role", False):
            raise PermissionDenied("Вы можете оплачивать только собственные заказы.")

        if order.status != Order.Status.PENDING:
            raise ValidationError(
                {"order_id": f"Оплата невозможна: текущий статус заказа '{order.status}'."}
            )

        if simulate_failure:
            payment = Payment.objects.create(
                order=order,
                amount=order.total_amount,
                status=Payment.Status.FAILED,
                provider=provider,
                failure_reason="Эмуляция отказа платежного шлюза (insufficient_funds).",
            )
            logger.warning(
                "payment_failed",
                payment_id=payment.id,
                order_id=order.id,
                transaction_id=str(payment.transaction_id),
            )
            return payment

        payment = Payment.objects.create(
            order=order,
            amount=order.total_amount,
            status=Payment.Status.SUCCEEDED,
            provider=provider,
        )

        OrderService.change_status(order=order, new_status=Order.Status.PAID, actor=user)

        logger.info(
            "payment_succeeded",
            payment_id=payment.id,
            order_id=order.id,
            amount=str(payment.amount),
            transaction_id=str(payment.transaction_id),
        )
        return payment