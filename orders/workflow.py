"""Both the HTML and API use the same order transitions."""

from django.db import transaction

from .models import Order
from .tasks import send_order_status_notification

S = Order.Status
NEXT = {S.SUBMITTED: S.PREPARING, S.PREPARING: S.READY, S.READY: S.COMPLETED}


def change(order, status):
    order.status = status
    order.save(update_fields=["status", "updated_at"])
    transaction.on_commit(
        lambda: send_order_status_notification.delay(order.pk, status), robust=True
    )


@transaction.atomic
def transition(pk, target):
    order = Order.objects.select_for_update().get(pk=pk)
    if target == S.CANCELLED:
        if order.status not in (S.DRAFT, S.SUBMITTED) or order.payments.exists():
            raise ValueError(
                "Only unpaid orders without a payment request can be cancelled."
            )
    elif target == S.SUBMITTED:
        if (
            order.status != S.DRAFT
            or not order.items.exists()
            or order.items.filter(menu_item__is_available=False).exists()
        ):
            raise ValueError("A draft needs available items before submission.")
    elif (
        NEXT.get(order.status) != target
        or not order.payments.filter(status="APPROVED").exists()
    ):
        raise ValueError("Check payment and the current order stage.")
    change(order, target)
    return order
