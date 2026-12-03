from datetime import timedelta

from django.db.models import DecimalField, OuterRef, Q, Subquery, Sum, Value
from django.db.models.functions import Coalesce
from django.http import HttpResponse
from django.utils import timezone
from django.utils.dateparse import parse_date, parse_datetime
from rest_framework import mixins, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.accounts import audit
from apps.accounts.exceptions import BusinessRuleError
from apps.accounts.mixins import OrgScopedViewSetMixin
from apps.accounts.permissions import ACCOUNTANT, CLERK, OWNER, STAFF
from apps.ledger import services as ledger_services
from apps.ledger.models import LedgerEntry
from apps.ledger.serializers import LedgerEntrySerializer
from apps.reports import exports, pdf

from .models import Farmer
from .serializers import FarmerLookupSerializer, FarmerSerializer


def _balance_subquery():
    return Coalesce(
        Subquery(LedgerEntry.objects.filter(farmer=OuterRef("pk")).values("farmer").annotate(t=Sum("amount")).values("t")[:1]),
        Value(0),
        output_field=DecimalField(max_digits=12, decimal_places=2),
    )


class FarmerViewSet(
    OrgScopedViewSetMixin,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.CreateModelMixin,
    mixins.UpdateModelMixin,
    viewsets.GenericViewSet,
):
    """Farmers are never deleted (ledger rows point at them); set status=suspended instead."""

    queryset = Farmer.objects.select_related("collection_point")
    serializer_class = FarmerSerializer
    http_method_names = ["get", "post", "patch", "head", "options"]
    filterset_fields = ["status", "collection_point", "county", "group_name"]
    ordering_fields = ["farmer_code", "full_name", "created_at"]
    role_map = {
        "list": STAFF,
        "retrieve": STAFF,
        "lookup": STAFF,
        "create": (CLERK, OWNER),
        "partial_update": (CLERK, OWNER),
        "ledger": (ACCOUNTANT, OWNER),
        "statement": (ACCOUNTANT, OWNER),
    }

    def get_queryset(self):
        qs = super().get_queryset()
        user = self.request.user
        if user.role == CLERK and self.action not in ("lookup",):
            qs = qs.filter(collection_point_id=user.collection_point_id)
        if user.role != CLERK and self.action in ("list", "retrieve"):
            qs = qs.annotate(balance=_balance_subquery())
        q = self.request.query_params.get("q", "").strip()
        if q:
            digits = q.replace(" ", "").lstrip("+")
            if digits.startswith("0") and len(digits) == 10:
                digits = "254" + digits[1:]
            qs = qs.filter(
                Q(farmer_code__iexact=q)
                | Q(farmer_code__iendswith=q.zfill(6) if q.isdigit() else q)
                | Q(mpesa_phone__contains=digits)
                | Q(full_name__icontains=q)
                | Q(national_id=q)
            )
        return qs

    def perform_update(self, serializer):
        if self.request.user.role == CLERK and "status" in serializer.validated_data:
            raise PermissionError("Only the owner can suspend or reactivate a farmer.")
        super().perform_update(serializer)

    @action(detail=False, methods=["get"])
    def lookup(self, request):
        """Compact list for search boxes and the Android cache. ?updated_since=ISO-8601 returns
        only farmers changed since the last sync. Not paginated."""
        qs = self.get_queryset().filter(status=Farmer.Status.ACTIVE)
        since = request.query_params.get("updated_since")
        if since:
            parsed = parse_datetime(since)
            if parsed is None:
                raise BusinessRuleError("Use an ISO-8601 timestamp.", "updated_since")
            qs = qs.filter(updated_at__gt=parsed)
        if request.user.role == CLERK and not request.query_params.get("q") and not since:
            qs = qs.filter(collection_point_id=request.user.collection_point_id)
        return Response({"server_time": timezone.now(), "results": FarmerLookupSerializer(qs[:5000], many=True).data})

    @action(detail=True, methods=["get"])
    def ledger(self, request, pk=None):
        farmer = self.get_object()
        entries = LedgerEntry.objects.filter(farmer=farmer).select_related("created_by").order_by("-entry_date", "-id")
        page = self.paginate_queryset(entries)
        data = LedgerEntrySerializer(page, many=True).data
        resp = self.get_paginated_response(data)
        resp.data["balance"] = str(sum((e.amount for e in LedgerEntry.objects.filter(farmer=farmer)), 0))
        return resp

    @action(detail=True, methods=["get"])
    def statement(self, request, pk=None):
        """?from=YYYY-MM-DD&to=YYYY-MM-DD&format=json|csv|pdf"""
        farmer = self.get_object()
        end = parse_date(request.query_params.get("to", "")) or timezone.localdate()
        start = parse_date(request.query_params.get("from", "")) or end - timedelta(days=30)
        if start > end:
            raise BusinessRuleError("'from' must be before 'to'.", "from")
        st = ledger_services.statement(farmer, start, end)
        fmt = request.query_params.get("format", "json")
        if fmt in ("csv", "pdf"):
            audit.record(
                "export", farmer, request=request, after={"report": f"statement.{fmt}", "from": str(start), "to": str(end)}
            )
        if fmt == "csv":
            return exports.statement_csv(st)
        if fmt == "pdf":
            resp = HttpResponse(pdf.farmer_statement(st), content_type="application/pdf")
            resp["Content-Disposition"] = f'attachment; filename="{farmer.farmer_code}-statement-{start}-{end}.pdf"'
            return resp
        return Response(
            {
                "farmer": FarmerSerializer(farmer, context=self.get_serializer_context()).data,
                "from": start,
                "to": end,
                "opening_balance": str(st["opening_balance"]),
                "closing_balance": str(st["closing_balance"]),
                "totals": {k: str(v) for k, v in st["totals"].items()},
                "entries": [
                    {**LedgerEntrySerializer(r["entry"]).data, "running_balance": str(r["running_balance"])} for r in st["rows"]
                ],
            }
        )
