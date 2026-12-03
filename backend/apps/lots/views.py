from django.http import HttpResponse
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.accounts import audit
from apps.accounts.exceptions import BusinessRuleError
from apps.accounts.mixins import OrgScopedViewSetMixin
from apps.accounts.permissions import ACCOUNTANT, OWNER
from apps.reports import pdf

from . import services
from .models import Buyer, Lot, Sale
from .serializers import BuyerSerializer, LotDeliveriesSerializer, LotSerializer, SaleSerializer

MANAGERS = (OWNER, ACCOUNTANT)


class BuyerViewSet(OrgScopedViewSetMixin, viewsets.ModelViewSet):
    queryset = Buyer.objects.all()
    serializer_class = BuyerSerializer
    role_map = {"*": MANAGERS}
    http_method_names = ["get", "post", "patch", "head", "options"]
    search_fields = ["name"]
    filterset_fields = ["type"]


class LotViewSet(OrgScopedViewSetMixin, viewsets.ModelViewSet):
    queryset = Lot.objects.select_related("buyer", "sale", "sale__buyer")
    serializer_class = LotSerializer
    role_map = {"*": MANAGERS}
    http_method_names = ["get", "post", "patch", "head", "options"]
    filterset_fields = ["status", "crop", "buyer"]
    search_fields = ["lot_code"]

    def perform_update(self, serializer):
        if serializer.instance.status == Lot.Status.SOLD:
            raise BusinessRuleError("A sold lot cannot be edited.")
        super().perform_update(serializer)

    @action(detail=True, methods=["post"], url_path="add-deliveries")
    def add_deliveries(self, request, pk=None):
        ser = LotDeliveriesSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        lot = services.add_deliveries(lot=self.get_object(), user=request.user, request=request, **ser.validated_data)
        return Response(LotSerializer(lot, context=self.get_serializer_context()).data)

    @action(detail=True, methods=["post"], url_path="remove-deliveries")
    def remove_deliveries(self, request, pk=None):
        ser = LotDeliveriesSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        lot = services.remove_deliveries(lot=self.get_object(), user=request.user, request=request, **ser.validated_data)
        return Response(LotSerializer(lot, context=self.get_serializer_context()).data)

    @action(detail=True, methods=["post"])
    def close(self, request, pk=None):
        lot = services.set_status(lot=self.get_object(), user=request.user, status=Lot.Status.CLOSED, request=request)
        return Response(LotSerializer(lot, context=self.get_serializer_context()).data)

    @action(detail=True, methods=["post"])
    def reopen(self, request, pk=None):
        lot = services.set_status(lot=self.get_object(), user=request.user, status=Lot.Status.OPEN, request=request)
        return Response(LotSerializer(lot, context=self.get_serializer_context()).data)

    @action(detail=True, methods=["get"])
    def traceability(self, request, pk=None):
        lot = self.get_object()
        rows = services.traceability_rows(lot)
        for r in rows:
            r["net_kg"] = str(r["net_kg"])
            r["dry_matter_pct"] = str(r["dry_matter_pct"]) if r["dry_matter_pct"] is not None else None
        return Response({"lot": LotSerializer(lot, context=self.get_serializer_context()).data, "rows": rows})

    @action(detail=True, methods=["get"], url_path="traceability.pdf")
    def traceability_pdf(self, request, pk=None):
        lot = self.get_object()
        content = pdf.traceability_report(lot, services.traceability_rows(lot))
        audit.record("export", lot, request=request, after={"report": "traceability.pdf"})
        resp = HttpResponse(content, content_type="application/pdf")
        resp["Content-Disposition"] = f'attachment; filename="{lot.lot_code}-traceability.pdf"'
        return resp

    @action(detail=True, methods=["get", "post", "patch"])
    def sale(self, request, pk=None):
        """GET the sale, POST to record it (lot becomes sold), PATCH to mark the buyer paid."""
        lot = self.get_object()
        existing = Sale.objects.filter(lot=lot).first()
        if request.method == "GET":
            if not existing:
                return Response({"detail": "No sale recorded."}, status=status.HTTP_404_NOT_FOUND)
            return Response(SaleSerializer(existing).data)
        ctx = self.get_serializer_context()
        if request.method == "POST":
            if existing:
                raise BusinessRuleError("This lot already has a sale. PATCH it instead.")
            if lot.status != Lot.Status.CLOSED:
                raise BusinessRuleError("Close the lot before recording its sale.")
            ser = SaleSerializer(data=request.data, context=ctx)
            ser.is_valid(raise_exception=True)
            sale = ser.save(organization=lot.organization, lot=lot, created_by=request.user)
            lot.status = Lot.Status.SOLD
            lot.buyer = sale.buyer
            lot.save(update_fields=["status", "buyer"])
            audit.record("create", sale, request=request)
            return Response(SaleSerializer(sale).data, status=status.HTTP_201_CREATED)
        if not existing:
            raise BusinessRuleError("Record the sale first.")
        before = audit.snapshot(existing)
        ser = SaleSerializer(existing, data=request.data, partial=True, context=ctx)
        ser.is_valid(raise_exception=True)
        sale = ser.save()
        audit.record("update", sale, request=request, before=before)
        return Response(SaleSerializer(sale).data)
