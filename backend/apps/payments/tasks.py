from celery import shared_task

from . import services
from .mpesa import build_mock_result


@shared_task(bind=True, max_retries=5, default_retry_delay=30)
def send_payment(self, payment_id):
    services.submit_payment(payment_id)


@shared_task
def mock_result_callback(originator_conversation_id, conversation_id, phone, amount):
    services.handle_result(build_mock_result(originator_conversation_id, conversation_id, phone, amount), kind="result")
