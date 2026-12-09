import json
import logging

from django.conf import settings
from django.http import Http404
from django.utils.crypto import constant_time_compare
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action, api_view, authentication_classes, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from apps.accounts.exceptions import BusinessRuleError
from apps.accounts.mixins import OrgScopedViewSetMixin
from apps.accounts.permissions import ACCOUNTANT, OWNER
from apps.deliveries.serializers import ReasonSerializer

from . import services
from .models import Payment, PayRun
from .serializers import (
    PaymentResolveSerializer,
    PaymentSerializer,
    PayRunCreateSerializer,
    PayRunDetailSerializer,
    PayRunSerializer,
)

log = logging.getLogger(__name__)


class PayRunViewSet(OrgScopedViewSetMixin, mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    queryset = PayRun.objects.select_related("created_by", "approved_by")
    filterset_fields = ["status"]
    role_map = {
        "list": (OWNER, ACCOUNTANT),
        "retrieve": (OWNER, ACCOUNTANT),
        "create": (ACCOUNTANT, OWNER),
        "approve": (OWNER,),
        "cancel": (OWNER, ACCOUNTANT),
        "execute": (OWNER, ACCOUNTANT),
        "retry_failed": (OWNER, ACCOUNTANT),
    }

    def get_serializer_class(self):
        return PayRunDetailSerializer if self.action == "retrieve" else PayRunSerializer

    def get_queryset(self):
        qs = super().get_queryset()
        if self.action == "retrieve":
            qs = qs.prefetch_related("payments__farmer")
        return qs

    def _detail(self, run):
        run = self.get_queryset().prefetch_related("payments__farmer").get(pk=run.pk)
        return Response(PayRunDetailSerializer(run).data)

    def create(self, request):
        ser = PayRunCreateSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        run = services.create_pay_run(
            organization=request.user.organization, user=request.user, request=request, **ser.validated_data
        )
        resp = self._detail(run)
        resp.status_code = status.HTTP_201_CREATED
        return resp

    @action(detail=True, methods=["post"])
    def approve(self, request, pk=None):
        return self._detail(services.approve_pay_run(pay_run=self.get_object(), user=request.user, request=request))

    @action(detail=True, methods=["post"])
    def cancel(self, request, pk=None):
        ser = ReasonSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        run = services.cancel_pay_run(
            pay_run=self.get_object(), user=request.user, reason=ser.validated_data["reason"], request=request
        )
        return self._detail(run)

    @action(detail=True, methods=["post"])
    def execute(self, request, pk=None):
        return self._detail(services.execute_pay_run(pay_run=self.get_object(), user=request.user, request=request))

    @action(detail=True, methods=["post"], url_path="retry-failed")
    def retry_failed(self, request, pk=None):
        return self._detail(services.retry_failed(pay_run=self.get_object(), user=request.user, request=request))


class PaymentViewSet(OrgScopedViewSetMixin, viewsets.ReadOnlyModelViewSet):
    queryset = Payment.objects.select_related("farmer")
    serializer_class = PaymentSerializer
    role_map = {"*": (OWNER, ACCOUNTANT), "resolve": (OWNER,)}
    filterset_fields = ["pay_run", "farmer", "status", "needs_review"]
    search_fields = ["mpesa_receipt", "farmer__farmer_code", "phone"]

    @action(detail=True, methods=["post"], url_path="check-status")
    def check_status(self, request, pk=None):
        """Ask Safaricom now about a payment that is still waiting for its result."""
        p = self.get_object()
        if p.status != Payment.Status.SENT:
            raise BusinessRuleError(f"Only a payment waiting for M-Pesa can be checked; this one is {p.status}.")
        services.query_payment_status(p.id, user=request.user, request=request, manual=True)
        p.refresh_from_db()
        return Response(PaymentSerializer(p).data)

    @action(detail=True, methods=["post"])
    def resolve(self, request, pk=None):
        """Owner settles a payment by hand after checking the M-Pesa statement."""
        ser = PaymentResolveSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        p = services.resolve_payment(payment=self.get_object(), user=request.user, request=request, **ser.validated_data)
        p.refresh_from_db()
        return Response(PaymentSerializer(p).data)


def _check_token(token):
    if not constant_time_compare(token, settings.MPESA["CALLBACK_TOKEN"]):
        raise Http404


def _body(request):
    try:
        return request.data if isinstance(request.data, dict) else json.loads(request.body or b"{}")
    except ValueError:
        return {}


@api_view(["POST"])
@authentication_classes([])
@permission_classes([AllowAny])
def b2c_result(request, token):
    """Safaricom ResultURL. Protected by a secret path token and matched against the
    stored OriginatorConversationID/ConversationID. Always answers 200 so Safaricom stops retrying."""
    _check_token(token)
    services.handle_result(_body(request), kind="result")
    return Response({"ResultCode": 0, "ResultDesc": "Accepted"})


@api_view(["POST"])
@authentication_classes([])
@permission_classes([AllowAny])
def b2c_timeout(request, token):
    _check_token(token)
    services.handle_result(_body(request), kind="timeout")
    return Response({"ResultCode": 0, "ResultDesc": "Accepted"})


@api_view(["POST"])
@authentication_classes([])
@permission_classes([AllowAny])
def status_result(request, token):
    """Safaricom ResultURL for Transaction Status Queries."""
    _check_token(token)
    services.handle_status_result(_body(request), kind="result")
    return Response({"ResultCode": 0, "ResultDesc": "Accepted"})


@api_view(["POST"])
@authentication_classes([])
@permission_classes([AllowAny])
def status_timeout(request, token):
    _check_token(token)
    services.handle_status_result(_body(request), kind="timeout")
    return Response({"ResultCode": 0, "ResultDesc": "Accepted"})


@api_view(["GET", "POST"])
def mpesa_balance(request):
    """GET: latest float reading. POST: ask Safaricom again (owner, accountant)."""
    if request.user.role not in (OWNER, ACCOUNTANT):
        return Response({"detail": "Only the owner or accountant can see the M-Pesa float."}, status=403)
    if request.method == "POST":
        row = services.request_balance_check(user=request.user, request=request)
        return Response(_balance_data(row, services.latest_balance()), status=202)
    return Response(_balance_data(None, services.latest_balance()))


def _balance_data(pending, latest):
    def one(b):
        if b is None:
            return None
        return {
            "utility_available": None if b.utility_available is None else str(b.utility_available),
            "working_available": None if b.working_available is None else str(b.working_available),
            "checked_at": b.checked_at,
            "requested_at": b.requested_at,
            "result_desc": b.result_desc,
        }

    return {
        "latest": one(latest),
        "request": one(pending),
        "max_age_minutes": settings.MPESA["BALANCE_MAX_AGE_MINUTES"],
    }


@api_view(["POST"])
@authentication_classes([])
@permission_classes([AllowAny])
def balance_result(request, token):
    _check_token(token)
    services.handle_balance_result(_body(request), kind="result")
    return Response({"ResultCode": 0, "ResultDesc": "Accepted"})


@api_view(["POST"])
@authentication_classes([])
@permission_classes([AllowAny])
def balance_timeout(request, token):
    _check_token(token)
    services.handle_balance_result(_body(request), kind="timeout")
    return Response({"ResultCode": 0, "ResultDesc": "Accepted"})
