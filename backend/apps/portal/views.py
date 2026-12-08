import secrets
from datetime import timedelta

from django.conf import settings
from django.contrib.auth.hashers import check_password, make_password
from django.db.models import Sum
from django.utils import timezone
from django.utils.dateparse import parse_date
from rest_framework import serializers
from rest_framework.decorators import api_view, authentication_classes, permission_classes, throttle_classes
from rest_framework.permissions import AllowAny, BasePermission
from rest_framework.response import Response
from rest_framework.throttling import SimpleRateThrottle

from apps.common.phone import normalize_phone
from apps.deliveries.models import Delivery
from apps.farmers.models import Farmer
from apps.ledger import services as ledger_services
from apps.ledger.models import LedgerEntry
from apps.notifications.messages import render
from apps.notifications.services import queue_sms
from apps.payments.models import Payment

from .auth import PortalFarmer, PortalTokenAuthentication, issue_token
from .models import FarmerOTP

MAX_ATTEMPTS = 5


class OtpThrottle(SimpleRateThrottle):
    """Limits code requests and guesses per phone number and per IP."""

    scope = "portal_otp"

    def get_cache_key(self, request, view):
        phone = str(request.data.get("phone", ""))[-9:]
        return f"throttle_portal_otp_{phone}_{self.get_ident(request)}"


class IsPortalFarmer(BasePermission):
    def has_permission(self, request, view):
        return isinstance(request.user, PortalFarmer)


class RequestCodeSerializer(serializers.Serializer):
    organization = serializers.SlugField()
    phone = serializers.CharField()

    def validate_phone(self, value):
        return normalize_phone(value)


class VerifySerializer(RequestCodeSerializer):
    code = serializers.RegexField(r"^\d{6}$")


def _farmer(org_slug, phone):
    return (
        Farmer.objects.filter(organization__slug=org_slug, mpesa_phone=phone, status=Farmer.Status.ACTIVE)
        .select_related("organization")
        .first()
    )


@api_view(["POST"])
@authentication_classes([])
@permission_classes([AllowAny])
@throttle_classes([OtpThrottle])
def request_code(request):
    ser = RequestCodeSerializer(data=request.data)
    ser.is_valid(raise_exception=True)
    farmer = _farmer(ser.validated_data["organization"], ser.validated_data["phone"])
    # Same answer whether or not the phone is registered, so the endpoint cannot be used to find farmers.
    if farmer:
        code = f"{secrets.randbelow(10**6):06d}"
        FarmerOTP.objects.filter(farmer=farmer, used_at__isnull=True).update(used_at=timezone.now())
        FarmerOTP.objects.create(
            farmer=farmer,
            code_hash=make_password(code),
            expires_at=timezone.now() + timedelta(minutes=settings.PORTAL_OTP_TTL_MINUTES),
        )
        queue_sms(
            organization=farmer.organization,
            farmer=farmer,
            phone=farmer.mpesa_phone,
            require_consent=False,
            message=render(
                "portal_otp", farmer, sig=farmer.organization.sms_signature, code=code, minutes=settings.PORTAL_OTP_TTL_MINUTES
            ),
            purpose="portal_otp",
        )
    return Response({"detail": "If this number is registered, a code has been sent by SMS."})


@api_view(["POST"])
@authentication_classes([])
@permission_classes([AllowAny])
@throttle_classes([OtpThrottle])
def verify_code(request):
    ser = VerifySerializer(data=request.data)
    ser.is_valid(raise_exception=True)
    farmer = _farmer(ser.validated_data["organization"], ser.validated_data["phone"])
    otp = FarmerOTP.objects.filter(farmer=farmer, used_at__isnull=True, expires_at__gt=timezone.now()).first() if farmer else None
    if otp is None or otp.attempts >= MAX_ATTEMPTS:
        return Response({"detail": "The code is wrong or has expired."}, status=400)
    otp.attempts += 1
    if not check_password(ser.validated_data["code"], otp.code_hash):
        otp.save(update_fields=["attempts"])
        return Response({"detail": "The code is wrong or has expired."}, status=400)
    otp.used_at = timezone.now()
    otp.save(update_fields=["attempts", "used_at"])
    return Response({"token": issue_token(farmer), "farmer": {"farmer_code": farmer.farmer_code, "full_name": farmer.full_name}})


@api_view(["GET"])
@authentication_classes([PortalTokenAuthentication])
@permission_classes([IsPortalFarmer])
def my_statement(request):
    farmer = request.user.farmer
    end = parse_date(request.query_params.get("to", "")) or timezone.localdate()
    start = parse_date(request.query_params.get("from", "")) or end - timedelta(days=60)
    st = ledger_services.statement(farmer, start, end)
    recent = (
        Delivery.objects.filter(farmer=farmer, delivered_at__date__gte=start)
        .exclude(status="void")
        .order_by("-delivered_at")[:100]
    )
    payments = Payment.objects.filter(farmer=farmer).exclude(status=Payment.Status.CANCELLED).order_by("-created_at")[:20]
    return Response(
        {
            "farmer": {
                "farmer_code": farmer.farmer_code,
                "full_name": farmer.full_name,
                "language": farmer.language,
                "organization": farmer.organization.name,
                "collection_point": farmer.collection_point.name,
            },
            "from": start,
            "to": end,
            "balance": str(LedgerEntry.objects.filter(farmer=farmer).aggregate(t=Sum("amount"))["t"] or 0),
            "opening_balance": str(st["opening_balance"]),
            "closing_balance": str(st["closing_balance"]),
            "entries": [
                {
                    "date": r["entry"].entry_date,
                    "type": r["entry"].entry_type,
                    "note": r["entry"].note,
                    "amount": str(r["entry"].amount),
                    "running_balance": str(r["running_balance"]),
                }
                for r in st["rows"]
            ],
            "deliveries": [
                {
                    "receipt_no": d.receipt_no,
                    "delivered_at": d.delivered_at,
                    "crop": d.crop,
                    "variety": d.variety,
                    "grade": d.grade,
                    "net_kg": str(d.net_kg),
                    "price_per_kg": str(d.price_per_kg),
                    "amount": str(d.amount),
                    "status": d.status,
                }
                for d in recent
            ],
            "payments": [
                {
                    "amount": str(p.amount),
                    "status": p.status,
                    "mpesa_receipt": p.mpesa_receipt,
                    "date": p.completed_at or p.created_at,
                }
                for p in payments
            ],
        }
    )
