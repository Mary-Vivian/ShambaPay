from rest_framework import mixins, status, viewsets
from rest_framework.response import Response

from apps.accounts.mixins import OrgScopedViewSetMixin
from apps.accounts.permissions import ACCOUNTANT, OWNER

from . import services
from .models import LedgerEntry
from .serializers import LedgerEntrySerializer, ManualEntrySerializer


class LedgerEntryViewSet(
    OrgScopedViewSetMixin, mixins.ListModelMixin, mixins.RetrieveModelMixin, mixins.CreateModelMixin, viewsets.GenericViewSet
):
    """GET lists entries; POST adds a deduction or advance. There is no update or delete."""

    queryset = LedgerEntry.objects.select_related("farmer", "created_by")
    serializer_class = LedgerEntrySerializer
    role_map = {"list": (OWNER, ACCOUNTANT), "retrieve": (OWNER, ACCOUNTANT), "create": (ACCOUNTANT, OWNER)}
    filterset_fields = {"farmer": ["exact"], "entry_type": ["exact"], "pay_run": ["exact"], "entry_date": ["gte", "lte"]}
    ordering = ["-created_at"]

    def create(self, request, *args, **kwargs):
        ser = ManualEntrySerializer(data=request.data, context=self.get_serializer_context())
        ser.is_valid(raise_exception=True)
        entry = services.add_manual_entry(
            organization=request.user.organization, user=request.user, request=request, **ser.validated_data
        )
        return Response(LedgerEntrySerializer(entry).data, status=status.HTTP_201_CREATED)
