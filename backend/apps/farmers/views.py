import re
import uuid
from datetime import timedelta

from django.db import IntegrityError, transaction
from django.db.models import DecimalField, OuterRef, Q, Subquery, Sum, Value
from django.db.models.functions import Coalesce
from django.http import HttpResponse
from django.utils import timezone
from django.utils.dateparse import parse_date, parse_datetime
from rest_framework import mixins, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response

from apps.accounts import audit
from apps.accounts.exceptions import BusinessRuleError
from apps.accounts.mixins import OrgScopedViewSetMixin
from apps.accounts.models import CollectionPoint
from apps.accounts.permissions import ACCOUNTANT, CLERK, OWNER, STAFF
from apps.common.phone import normalize_phone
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
    LOOKUP_PAGE = 2000
    http_method_names = ["get", "post", "patch", "head", "options"]
    filterset_fields = ["status", "collection_point", "county", "group_name"]
    ordering_fields = ["farmer_code", "full_name", "created_at"]
    role_map = {
        "list": STAFF,
        "retrieve": STAFF,
        "lookup": STAFF,
        "sync": (CLERK, OWNER),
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
        """Compact list for search boxes and the Android cache.

        `?q=` searches active farmers in every collection point (a farmer may deliver
        anywhere). Without `q` it feeds the phone cache, which for a clerk holds only
        their own collection point: the first call returns every active farmer there,
        and `?updated_since=<server_time>&after_id=<id>` returns what changed since,
        plus `removed`: ids the phone should drop because the farmer was suspended or
        moved to another collection point. Pages hold LOOKUP_PAGE rows ordered by
        (updated_at, id); while `has_more` is true, call again with the returned
        `server_time` and `after_id`."""
        qs = self.get_queryset()
        user = request.user
        if request.query_params.get("q"):
            rows = qs.filter(status=Farmer.Status.ACTIVE)[:50]
            return Response(
                {
                    "server_time": timezone.now(),
                    "after_id": None,
                    "has_more": False,
                    "removed": [],
                    "results": FarmerLookupSerializer(rows, many=True).data,
                }
            )

        started = timezone.now()
        since = request.query_params.get("updated_since")
        after_id = request.query_params.get("after_id") or "0"
        if not after_id.isdigit():
            raise BusinessRuleError("after_id must be a whole number.", "after_id")
        if since:
            parsed = parse_datetime(since)
            if parsed is None:
                raise BusinessRuleError("Use an ISO-8601 timestamp.", "updated_since")
            # Changes since the last sync, in any state, so the phone can drop farmers
            # that were suspended or moved away.
            qs = qs.filter(Q(updated_at__gt=parsed) | Q(updated_at=parsed, id__gt=int(after_id)))
        else:
            qs = qs.filter(status=Farmer.Status.ACTIVE)
            if user.role == CLERK:
                qs = qs.filter(collection_point_id=user.collection_point_id)
        rows = list(qs.order_by("updated_at", "id")[: self.LOOKUP_PAGE + 1])
        has_more = len(rows) > self.LOOKUP_PAGE
        rows = rows[: self.LOOKUP_PAGE]

        keep, removed = [], []
        for f in rows:
            visible = f.status == Farmer.Status.ACTIVE and (
                user.role != CLERK or f.collection_point_id == user.collection_point_id
            )
            (keep if visible else removed).append(f)
        if has_more:
            server_time, last_id = rows[-1].updated_at, rows[-1].id
        else:
            # Overlap by two minutes so a row committed by a transaction that started
            # before this request is not missed; the phone upserts, so repeats are harmless.
            server_time, last_id = started - timedelta(minutes=2), 0
        return Response(
            {
                "server_time": server_time,
                "after_id": last_id,
                "has_more": has_more,
                "removed": [f.id for f in removed],
                "results": FarmerLookupSerializer(keep, many=True).data,
            }
        )

    @action(detail=False, methods=["post"])
    def sync(self, request):
        """Upload farmers registered offline on the Android app, at most 100 per call.
        Each item needs a `client_uuid`. Results per item: `created`, `duplicate` (this
        client_uuid was already uploaded), `matched` (a farmer with the same national ID
        and phone already exists, so the phone should use that farmer) or `error`."""
        items = request.data.get("farmers") if isinstance(request.data, dict) else None
        if not isinstance(items, list) or not items:
            raise BusinessRuleError("Send a non-empty list of farmers.", "farmers")
        if len(items) > 100:
            raise BusinessRuleError("Send at most 100 farmers per request.", "farmers")
        results = [self._sync_one(request, raw) for raw in items]
        summary = {k: sum(1 for r in results if r["result"] == k) for k in ("created", "duplicate", "matched", "error")}
        return Response({"summary": summary, "results": results})

    def _sync_one(self, request, raw):
        org = request.user.organization
        if not isinstance(raw, dict):
            return {"client_uuid": "", "result": "error", "errors": {"non_field_errors": ["Each farmer must be an object."]}}
        client_uuid = str(raw.get("client_uuid") or "")
        try:
            cu = uuid.UUID(client_uuid)
        except ValueError:
            return {"client_uuid": client_uuid, "result": "error", "errors": {"client_uuid": ["A valid UUID is required."]}}

        def found(result, farmer):
            return {"client_uuid": client_uuid, "result": result, "farmer": FarmerLookupSerializer(farmer).data}

        existing = Farmer.objects.filter(organization=org, client_uuid=cu).first()
        if existing:
            return found("duplicate", existing)

        data = {k: v for k, v in raw.items() if k != "client_uuid"}
        if request.user.role == CLERK or not data.get("collection_point"):
            # An owner has no collection point of their own: use the only one the business has.
            data["collection_point"] = request.user.collection_point_id or self._only_collection_point(org)
        if not data["collection_point"]:
            return {
                "client_uuid": client_uuid,
                "result": "error",
                "errors": {
                    "collection_point": [
                        "Choose the collection point this farmer delivers to. On the phone, set it under Account."
                    ]
                },
            }
        try:
            phone = normalize_phone(str(data.get("mpesa_phone", "")))
        except ValidationError:
            phone = None
        national_id = re.sub(r"\s", "", str(data.get("national_id", "")))
        if phone and national_id:
            same = Farmer.objects.filter(organization=org, mpesa_phone=phone, national_id=national_id).first()
            if same:
                # The farmer was already registered (at another point, or on the web).
                return found("matched", same)

        ser = FarmerSerializer(data=data, context=self.get_serializer_context())
        if not ser.is_valid():
            return {"client_uuid": client_uuid, "result": "error", "errors": ser.errors}
        try:
            with transaction.atomic():
                farmer = ser.save(organization=org, created_by=request.user, client_uuid=cu)
                audit.record("create", farmer, request=request, after={**audit.snapshot(farmer), "source": "android"})
        except IntegrityError:
            existing = Farmer.objects.filter(organization=org, client_uuid=cu).first()
            if existing:
                return found("duplicate", existing)
            return {
                "client_uuid": client_uuid,
                "result": "error",
                "errors": {"non_field_errors": ["Phone or national ID is already registered."]},
            }
        return found("created", farmer)

    @staticmethod
    def _only_collection_point(org):
        ids = list(CollectionPoint.objects.filter(organization=org, is_active=True).values_list("id", flat=True)[:2])
        return ids[0] if len(ids) == 1 else None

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
