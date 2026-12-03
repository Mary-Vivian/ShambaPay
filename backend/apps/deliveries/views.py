import django_filters
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.accounts.exceptions import BusinessRuleError
from apps.accounts.mixins import OrgScopedViewSetMixin
from apps.accounts.permissions import ACCOUNTANT, CLERK, OWNER, STAFF

from . import services
from .models import Delivery
from .serializers import (
    AdjustInputSerializer,
    BulkApproveSerializer,
    DeliveryAdjustmentSerializer,
    DeliveryInputSerializer,
    DeliverySerializer,
    ReasonSerializer,
    SyncSerializer,
)


class DeliveryFilter(django_filters.FilterSet):
    date_from = django_filters.DateFilter(field_name="delivered_at", lookup_expr="date__gte")
    date_to = django_filters.DateFilter(field_name="delivered_at", lookup_expr="date__lte")
    unassigned = django_filters.BooleanFilter(field_name="lot", lookup_expr="isnull")

    class Meta:
        model = Delivery
        fields = ["status", "farmer", "collection_point", "crop", "grade", "lot", "clerk", "source"]


class DeliveryViewSet(OrgScopedViewSetMixin, mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    queryset = Delivery.objects.select_related("farmer", "collection_point", "clerk", "lot").prefetch_related("adjustments")
    serializer_class = DeliverySerializer
    filterset_class = DeliveryFilter
    search_fields = ["receipt_no", "farmer__farmer_code", "farmer__full_name", "farmer__mpesa_phone"]
    ordering_fields = ["delivered_at", "amount", "net_kg"]
    role_map = {
        "list": STAFF,
        "retrieve": STAFF,
        "create": (CLERK, OWNER),
        "sync": (CLERK, OWNER),
        "approve": (ACCOUNTANT, OWNER),
        "approve_bulk": (ACCOUNTANT, OWNER),
        "adjust": (ACCOUNTANT, OWNER),
        "void": (CLERK, ACCOUNTANT, OWNER),
    }

    def get_queryset(self):
        qs = super().get_queryset()
        if self.request.user.role == CLERK:
            qs = qs.filter(collection_point_id=self.request.user.collection_point_id)
        return qs

    def create(self, request):
        ser = DeliveryInputSerializer(data=request.data, context={**self.get_serializer_context(), "user": request.user})
        ser.is_valid(raise_exception=True)
        existing = Delivery.objects.filter(client_uuid=ser.validated_data["client_uuid"]).first()
        if existing:
            if existing.organization_id != request.user.organization_id:
                raise BusinessRuleError("This client_uuid has already been used.", "client_uuid")
            return Response(DeliverySerializer(existing).data, status=status.HTTP_200_OK)
        delivery = services.record_delivery(
            organization=request.user.organization, user=request.user, data=ser.validated_data, request=request
        )
        return Response(DeliverySerializer(delivery).data, status=status.HTTP_201_CREATED)

    @action(detail=False, methods=["post"])
    def sync(self, request):
        ser = SyncSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        results = services.sync_batch(
            organization=request.user.organization, user=request.user, items=ser.validated_data["deliveries"], request=request
        )
        summary = {k: sum(1 for r in results if r["result"] == k) for k in ("created", "duplicate", "error")}
        return Response({"summary": summary, "results": results})

    @action(detail=True, methods=["post"])
    def approve(self, request, pk=None):
        delivery = services.approve_delivery(delivery=self.get_object(), user=request.user, request=request)
        return Response(DeliverySerializer(delivery).data)

    @action(detail=False, methods=["post"], url_path="approve-bulk")
    def approve_bulk(self, request):
        ser = BulkApproveSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        approved, errors = [], []
        for d in self.get_queryset().filter(pk__in=ser.validated_data["ids"]):
            try:
                services.approve_delivery(delivery=d, user=request.user, request=request)
                approved.append(d.id)
            except BusinessRuleError as exc:
                errors.append({"id": d.id, "receipt_no": d.receipt_no, "error": exc.detail.get("detail")})
        return Response({"approved": approved, "errors": errors})

    @action(detail=True, methods=["post"])
    def adjust(self, request, pk=None):
        ser = AdjustInputSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        adj = services.adjust_delivery(delivery=self.get_object(), user=request.user, request=request, **ser.validated_data)
        return Response(DeliveryAdjustmentSerializer(adj).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"])
    def void(self, request, pk=None):
        ser = ReasonSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        delivery = services.void_delivery(
            delivery=self.get_object(), user=request.user, reason=ser.validated_data["reason"], request=request
        )
        return Response(DeliverySerializer(delivery).data)
