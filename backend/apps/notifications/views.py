from django.conf import settings
from django.http import Http404
from django.utils.crypto import constant_time_compare
from rest_framework import viewsets
from rest_framework.decorators import api_view, authentication_classes, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from apps.accounts.mixins import OrgScopedViewSetMixin
from apps.accounts.permissions import ACCOUNTANT, OWNER

from .models import SmsLog
from .serializers import SmsLogSerializer


class SmsLogViewSet(OrgScopedViewSetMixin, viewsets.ReadOnlyModelViewSet):
    queryset = SmsLog.objects.select_related("farmer")
    serializer_class = SmsLogSerializer
    role_map = {"*": (OWNER, ACCOUNTANT)}
    filterset_fields = ["farmer", "status", "purpose"]


AT_STATUS = {
    "Success": SmsLog.Status.DELIVERED,
    "Sent": SmsLog.Status.SENT,
    "Buffered": SmsLog.Status.SENT,
    "Rejected": SmsLog.Status.FAILED,
    "Failed": SmsLog.Status.FAILED,
}


@api_view(["POST"])
@authentication_classes([])
@permission_classes([AllowAny])
def delivery_report(request, token):
    """Africa's Talking delivery-report callback (form-encoded id, status, failureReason)."""
    if not constant_time_compare(token, settings.SMS["CALLBACK_TOKEN"]):
        raise Http404
    message_id = request.data.get("id", "")
    sms = SmsLog.objects.filter(provider_message_id=message_id).first() if message_id else None
    if sms:
        sms.status = AT_STATUS.get(request.data.get("status"), sms.status)
        sms.error = (request.data.get("failureReason") or "")[:255]
        sms.save(update_fields=["status", "error", "updated_at"])
    return Response({"ok": True})
