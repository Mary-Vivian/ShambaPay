from rest_framework import mixins, viewsets
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from . import audit
from .mixins import OrgScopedViewSetMixin
from .models import AuditLog, CollectionPoint, Organization, User
from .permissions import ACCOUNTANT, CLERK, OWNER, STAFF, RolePermission, roles
from .serializers import (
    AuditLogSerializer,
    CollectionPointSerializer,
    LoginSerializer,
    MeSerializer,
    OrganizationSerializer,
    UserSerializer,
)


class LoginView(TokenObtainPairView):
    serializer_class = LoginSerializer
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "login"


class RefreshView(TokenRefreshView):
    pass


@api_view(["GET"])
@permission_classes([roles(*STAFF)])
def me(request):
    return Response(MeSerializer(request.user).data)


class OrganizationView(viewsets.GenericViewSet, mixins.RetrieveModelMixin, mixins.UpdateModelMixin):
    """GET/PATCH /organization/ : the caller's own business settings."""

    serializer_class = OrganizationSerializer
    permission_classes = [RolePermission]
    role_map = {"retrieve": STAFF, "partial_update": (OWNER,), "update": (OWNER,)}
    queryset = Organization.objects.all()

    def get_object(self):
        return self.request.user.organization

    def perform_update(self, serializer):
        before = audit.snapshot(serializer.instance)
        instance = serializer.save()
        audit.record("update", instance, request=self.request, before=before, organization=instance)


class CollectionPointViewSet(OrgScopedViewSetMixin, viewsets.ModelViewSet):
    serializer_class = CollectionPointSerializer
    queryset = CollectionPoint.objects.all()
    role_map = {"list": STAFF, "retrieve": STAFF, "*": (OWNER,)}
    http_method_names = ["get", "post", "patch", "head", "options"]

    def get_queryset(self):
        qs = super().get_queryset()
        if self.request.user.role == CLERK:
            qs = qs.filter(pk=self.request.user.collection_point_id)
        return qs


class UserViewSet(OrgScopedViewSetMixin, viewsets.ModelViewSet):
    """Owners manage staff accounts. Users are deactivated, never deleted."""

    serializer_class = UserSerializer
    queryset = User.objects.select_related("collection_point").order_by("name")
    role_map = {"*": (OWNER,)}
    http_method_names = ["get", "post", "patch", "head", "options"]
    filterset_fields = ["role", "is_active", "collection_point"]
    search_fields = ["name", "email", "phone"]

    def perform_update(self, serializer):
        if serializer.instance == self.request.user and serializer.validated_data.get("is_active") is False:
            from .exceptions import BusinessRuleError

            raise BusinessRuleError("You cannot deactivate your own account.")
        super().perform_update(serializer)


class AuditLogViewSet(OrgScopedViewSetMixin, viewsets.ReadOnlyModelViewSet):
    serializer_class = AuditLogSerializer
    queryset = AuditLog.objects.select_related("user")
    role_map = {"*": (OWNER, ACCOUNTANT)}
    filterset_fields = ["entity", "entity_id", "action", "user"]
