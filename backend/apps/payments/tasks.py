from celery import shared_task

from . import services
from .mpesa import build_mock_balance_result, build_mock_result, build_mock_status_result


@shared_task(bind=True, max_retries=5, default_retry_delay=30)
def send_payment(self, payment_id):
    services.submit_payment(payment_id)


@shared_task
def mock_result_callback(originator_conversation_id, conversation_id, phone, amount):
    services.handle_result(build_mock_result(originator_conversation_id, conversation_id, phone, amount), kind="result")


@shared_task
def check_stuck_payments():
    """Celery beat, every 5 minutes: query Safaricom about payments still waiting for a callback."""
    return services.check_stuck_payments()


@shared_task
def mock_status_callback(query_ocid, conversation_id, original_ocid, phone, amount):
    services.handle_status_result(
        build_mock_status_result(query_ocid, conversation_id, original_ocid, phone, amount), kind="result"
    )


@shared_task
def mock_balance_callback(query_ocid, conversation_id):
    services.handle_balance_result(build_mock_balance_result(query_ocid, conversation_id), kind="result")
