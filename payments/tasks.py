from celery import shared_task


@shared_task
def send_payment_notification(payment_id, status):
    print(f"Payment {payment_id} changed to {status}")
