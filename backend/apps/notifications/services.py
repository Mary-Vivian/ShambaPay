from django.db import transaction

from .models import SmsLog


def queue_sms(*, organization, phone, message, farmer=None, purpose="", ref=None, require_consent=True):
    """Create the sms_logs row inside the caller's transaction and send it after commit,
    so a rolled-back delivery never produces a receipt SMS."""
    if require_consent and farmer is not None and not farmer.consent_sms:
        return SmsLog.objects.create(
            organization=organization,
            farmer=farmer,
            phone=phone,
            message=message,
            purpose=purpose,
            ref_type=ref[0] if ref else "",
            ref_id=str(ref[1]) if ref else "",
            status=SmsLog.Status.SKIPPED,
        )
    sms = SmsLog.objects.create(
        organization=organization,
        farmer=farmer,
        phone=phone,
        message=message,
        purpose=purpose,
        ref_type=ref[0] if ref else "",
        ref_id=str(ref[1]) if ref else "",
    )
    from .tasks import send_sms

    transaction.on_commit(lambda: send_sms.delay(sms.id))
    return sms
