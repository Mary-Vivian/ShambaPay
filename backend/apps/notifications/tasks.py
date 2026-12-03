from celery import shared_task

from .models import SmsLog
from .providers import get_provider


@shared_task(bind=True, max_retries=3, default_retry_delay=60)
def send_sms(self, sms_id):
    sms = SmsLog.objects.filter(pk=sms_id, status=SmsLog.Status.QUEUED).first()
    if sms is None:
        return
    provider = get_provider()
    result = provider.send(sms.phone, sms.message)
    sms.provider = provider.name
    if result.ok:
        sms.status = SmsLog.Status.SENT
        sms.provider_message_id = result.message_id
        sms.cost = result.cost
        sms.error = ""
        sms.save()
        return
    sms.error = result.error[:255]
    if result.error.startswith("network") and self.request.retries < self.max_retries:
        sms.save()
        raise self.retry()
    sms.status = SmsLog.Status.FAILED
    sms.save()
