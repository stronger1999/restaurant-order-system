from uuid import uuid4

from django.conf import settings
from django.db import transaction

from orders.models import Order
from orders.workflow import change

from .models import Payment
from .tasks import send_payment_notification


def notify(payment):
    pk, status = payment.pk, payment.status
    transaction.on_commit(
        lambda: send_payment_notification.delay(pk, status), robust=True
    )


def sandbox(payment, token):
    """No card or BLIK numbers are collected. Stripe is test-mode only."""
    if token in ("demo_success", "demo_fail"):
        return token == "demo_success"
    if settings.STRIPE_DEMO_MODE:
        if token not in ("tok_success", "tok_fail"):
            raise ValueError("Use tok_success or tok_fail.")
        return token == "tok_success"
    if not settings.STRIPE_SECRET_KEY.startswith("sk_test_") or token not in (
        "pm_card_visa",
        "pm_card_chargeDeclined",
    ):
        raise ValueError("Stripe test key and a supported test method are required.")
    import stripe

    try:
        intent = stripe.PaymentIntent.create(
            api_key=settings.STRIPE_SECRET_KEY,
            amount=int(payment.amount * 100),
            currency="pln",
            payment_method=token,
            payment_method_types=["card"],
            confirm=True,
            idempotency_key=f"numidia-{payment.order_id}-{payment.pk}",
        )
    except stripe.CardError:
        return False
    except stripe.StripeError as exc:
        raise ValueError("Stripe test service unavailable.") from exc
    payment.transaction_reference = intent.id
    return intent.status == "succeeded"


@transaction.atomic
def start(order_id, token=None, *, web=False):
    order = Order.objects.select_for_update().get(pk=order_id)
    if order.status not in ("DRAFT", "SUBMITTED") or order.payments.exists():
        raise ValueError("This order already has a payment or is closed.")
    if (
        order.total_amount <= 0
        or order.items.filter(menu_item__is_available=False).exists()
    ):
        raise ValueError(
            "Check that all items are available and the total is positive."
        )
    if order.table_id and not order.table.is_active:
        raise ValueError("This table is no longer available.")
    if token is not None and not web and token.startswith("demo_"):
        raise ValueError("Invalid API test token.")
    payment = Payment.objects.create(
        order=order,
        amount=order.total_amount,
        method="ONLINE" if token is not None else "OFFLINE",
    )
    if token is not None:
        payment.transaction_reference = "DEMO-" + uuid4().hex[:12]
        if sandbox(payment, token):
            payment.status = "APPROVED"
        else:
            payment.status = "FAILED"
            payment.failure_reason = "Demo payment declined. No money was charged."
        payment.save()
    change(order, "REJECTED" if payment.status == "FAILED" else "SUBMITTED")
    notify(payment)
    return payment


@transaction.atomic
def decide(pk, user, approve):
    if not user.is_staff:
        raise ValueError("Staff only.")
    order = Order.objects.select_for_update().get(payments__pk=pk)
    payment = Payment.objects.select_for_update().get(pk=pk)
    if (
        payment.method != "OFFLINE"
        or payment.status != "PENDING"
        or order.status != "SUBMITTED"
    ):
        raise ValueError("Only a pending counter payment can be reviewed.")
    payment.status = "APPROVED" if approve else "REJECTED"
    payment.approved_by = user
    payment.save()
    if not approve:
        change(order, "REJECTED")
    notify(payment)
    return payment
