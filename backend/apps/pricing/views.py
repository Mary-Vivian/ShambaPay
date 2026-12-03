from django.utils import timezone
from django.utils.dateparse import parse_date
from rest_framework import mixins, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.accounts.mixins import OrgScopedViewSetMixin
from apps.accounts.permissions import OWNER, STAFF

from .models import PriceListEntry, current_prices
from .serializers import PriceSerializer


class PriceViewSet(
    OrgScopedViewSetMixin, mixins.ListModelMixin, mixins.RetrieveModelMixin, mixins.CreateModelMixin, viewsets.GenericViewSet
):
    queryset = PriceListEntry.objects.select_related("set_by")
    serializer_class = PriceSerializer
    creator_field = "set_by"
    role_map = {"list": STAFF, "retrieve": STAFF, "current": STAFF, "create": (OWNER,)}
    filterset_fields = ["crop", "variety", "grade"]

    @action(detail=False, methods=["get"])
    def current(self, request):
        on = parse_date(request.query_params.get("date", "")) or timezone.localdate()
        rows = current_prices(request.user.organization, on)
        return Response({"date": on, "results": PriceSerializer(rows, many=True).data})
