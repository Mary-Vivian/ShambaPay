from datetime import timedelta
from decimal import Decimal

from django.db.models import Count, Q, Sum
from django.db.models.functions import TruncDate
from django.utils import timezone
from django.utils.dateparse import parse_date
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response

from apps.accounts import audit
from apps.accounts.exceptions import BusinessRuleError
from apps.accounts.permissions import ACCOUNTANT, CLERK, OWNER, STAFF, roles
from apps.deliveries.models import Delivery
from apps.farmers.models import Farmer
from apps.ledger.models import LedgerEntry
from apps.payments.models import Payment, PayRun

from .exports import csv_response


def _date_param(request, name, default):
    raw = request.query_params.get(name)
    if not raw:
        return default
    value = parse_date(raw)
    if value is None:
        raise BusinessRuleError("Use YYYY-MM-DD.", name)
    return value


@api_view(["GET"])
@permission_classes([roles(OWNER, ACCOUNTANT, CLERK)])
def daily_collection(request):
    """Totals per collection point, crop and grade for one day. ?date=YYYY-MM-DD&format=csv"""
    user = request.user
    day = _date_param(request, "date", timezone.localdate())
    qs = Delivery.objects.filter(organization=user.organization, delivered_at__date=day).exclude(status=Delivery.Status.VOID)
    if user.role == CLERK:
        qs = qs.filter(collection_point=user.collection_point)
    elif request.query_params.get("collection_point"):
        qs = qs.filter(collection_point_id=request.query_params["collection_point"])
    rows = list(
        qs.values("collection_point__name", "crop", "variety", "grade")
        .annotate(
            deliveries=Count("id"),
            farmers=Count("farmer", distinct=True),
            net_kg=Sum("net_kg"),
            amount=Sum("amount"),
            approved=Count("id", filter=Q(status=Delivery.Status.APPROVED)),
        )
        .order_by("collection_point__name", "crop", "variety", "grade")
    )
    totals = qs.aggregate(
        deliveries=Count("id"), farmers=Count("farmer", distinct=True), net_kg=Sum("net_kg"), amount=Sum("amount")
    )
    if request.query_params.get("format") == "csv":
        return csv_response(
            f"daily-collection-{day}.csv",
            ["collection_point", "crop", "variety", "grade", "deliveries", "farmers", "approved", "net_kg", "amount_kes"],
            [
                [
                    r["collection_point__name"],
                    r["crop"],
                    r["variety"],
                    r["grade"],
                    r["deliveries"],
                    r["farmers"],
                    r["approved"],
                    f"{r['net_kg']:.2f}",
                    f"{r['amount']:.2f}",
                ]
                for r in rows
            ],
        )
    for r in rows:
        r["collection_point"] = r.pop("collection_point__name")
        r["net_kg"] = f"{r['net_kg']:.2f}"
        r["amount"] = f"{r['amount']:.2f}"
    return Response(
        {
            "date": day,
            "rows": rows,
            "totals": {
                "deliveries": totals["deliveries"],
                "farmers": totals["farmers"],
                "net_kg": f"{totals['net_kg'] or Decimal('0'):.2f}",
                "amount": f"{totals['amount'] or Decimal('0'):.2f}",
            },
        }
    )


@api_view(["GET"])
@permission_classes([roles(OWNER, ACCOUNTANT)])
def payments_csv(request):
    """?pay_run=ID or ?date_from=&date_to= (completed date)."""
    qs = Payment.objects.filter(organization=request.user.organization).select_related("farmer", "pay_run")
    if request.query_params.get("pay_run"):
        qs = qs.filter(pay_run_id=request.query_params["pay_run"])
    else:
        start = _date_param(request, "date_from", timezone.localdate() - timedelta(days=30))
        end = _date_param(request, "date_to", timezone.localdate())
        qs = qs.filter(created_at__date__gte=start, created_at__date__lte=end)
    audit.record("export", request.user, request=request, after={"report": "payments.csv", "params": dict(request.query_params)})
    return csv_response(
        f"payments-{timezone.localdate()}.csv",
        [
            "pay_run",
            "period_start",
            "period_end",
            "farmer_code",
            "farmer_name",
            "phone",
            "amount_kes",
            "status",
            "mpesa_receipt",
            "result_code",
            "result_desc",
            "attempts",
            "completed_at",
        ],
        [
            [
                p.pay_run_id,
                p.pay_run.period_start,
                p.pay_run.period_end,
                p.farmer.farmer_code,
                p.farmer.full_name,
                p.phone,
                f"{p.amount:.2f}",
                p.status,
                p.mpesa_receipt,
                p.result_code,
                p.result_desc,
                p.attempts,
                timezone.localtime(p.completed_at).isoformat() if p.completed_at else "",
            ]
            for p in qs.order_by("pay_run_id", "farmer__farmer_code")
        ],
    )


@api_view(["GET"])
@permission_classes([roles(*STAFF)])
def dashboard(request):
    """Headline numbers and 30-day series for the dashboard charts."""
    user = request.user
    org = user.organization
    today = timezone.localdate()
    start = today - timedelta(days=29)
    deliveries = Delivery.objects.filter(organization=org).exclude(status=Delivery.Status.VOID)
    if user.role == CLERK:
        deliveries = deliveries.filter(collection_point=user.collection_point)
    window = deliveries.filter(delivered_at__date__gte=start)
    by_day = {
        r["day"]: r
        for r in window.annotate(day=TruncDate("delivered_at"))
        .values("day")
        .annotate(net_kg=Sum("net_kg"), amount=Sum("amount"), n=Count("id"))
    }
    series = []
    for i in range(30):
        d = start + timedelta(days=i)
        r = by_day.get(d, {})
        series.append(
            {
                "date": d,
                "net_kg": f"{r.get('net_kg') or 0:.2f}",
                "amount": f"{r.get('amount') or 0:.2f}",
                "deliveries": r.get("n", 0),
            }
        )
    by_crop = [
        {"crop": r["crop"], "net_kg": f"{r['kg']:.2f}", "amount": f"{r['amt']:.2f}"}
        for r in window.values("crop").annotate(kg=Sum("net_kg"), amt=Sum("amount")).order_by("-kg")
    ]
    by_point = [
        {"collection_point": r["collection_point__name"], "net_kg": f"{r['kg']:.2f}", "amount": f"{r['amt']:.2f}"}
        for r in window.values("collection_point__name").annotate(kg=Sum("net_kg"), amt=Sum("amount")).order_by("-kg")
    ]
    data = {
        "today": {
            "deliveries": deliveries.filter(delivered_at__date=today).count(),
            "net_kg": f"{deliveries.filter(delivered_at__date=today).aggregate(t=Sum('net_kg'))['t'] or 0:.2f}",
        },
        "pending_approval": deliveries.filter(status=Delivery.Status.RECORDED).count(),
        "series": series,
        "by_crop": by_crop,
        "by_collection_point": by_point,
    }
    if user.role != CLERK:
        owed = LedgerEntry.objects.filter(organization=org).aggregate(t=Sum("amount"))["t"] or Decimal("0")
        from apps.payments.services import latest_balance, next_pay_run_forecast

        forecast = next_pay_run_forecast(org)
        float_reading = latest_balance()
        awaiting = deliveries.filter(status=Delivery.Status.RECORDED).aggregate(t=Sum("amount"))["t"] or Decimal("0")
        data.update(
            {
                "farmers": Farmer.objects.filter(organization=org, status=Farmer.Status.ACTIVE).count(),
                "total_owed": f"{owed:.2f}",
                # Cash a pay run created today would send, for topping up the M-Pesa float.
                "next_pay_run": {
                    "amount": f"{forecast['amount']:.2f}",
                    "farmers": forecast["farmers"],
                    "carried_forward": f"{forecast['carried_forward']:.2f}",
                    "awaiting_approval_amount": f"{awaiting:.2f}",
                },
                "mpesa_float": None
                if float_reading is None
                else {"utility_available": f"{float_reading.utility_available:.2f}", "checked_at": float_reading.checked_at},
                "paid_30d": f"{Payment.objects.filter(organization=org, status=Payment.Status.SUCCESS, completed_at__date__gte=start).aggregate(t=Sum('amount'))['t'] or 0:.2f}",
                "payments_by_status": {
                    r["status"]: r["n"]
                    for r in Payment.objects.filter(organization=org, created_at__date__gte=start)
                    .values("status")
                    .annotate(n=Count("id"))
                },
                "open_pay_runs": PayRun.objects.filter(
                    organization=org,
                    status__in=[
                        PayRun.Status.DRAFT,
                        PayRun.Status.APPROVED,
                        PayRun.Status.PROCESSING,
                        PayRun.Status.PARTIALLY_FAILED,
                    ],
                ).count(),
            }
        )
    return Response(data)
