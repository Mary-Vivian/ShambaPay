from . import audit
from .permissions import RolePermission


class OrgScopedViewSetMixin:
    """Restricts every queryset to the caller's organization, stamps new rows with
    organization and creator, and writes an audit row on create and update."""

    permission_classes = [RolePermission]
    creator_field = "created_by"

    def get_queryset(self):
        return super().get_queryset().filter(organization_id=self.request.user.organization_id)

    def get_serializer_context(self):
        ctx = super().get_serializer_context()
        ctx["organization"] = getattr(self.request.user, "organization", None)
        return ctx

    def perform_create(self, serializer):
        extra = {"organization": self.request.user.organization}
        model = serializer.Meta.model
        if self.creator_field and any(f.name == self.creator_field for f in model._meta.fields):
            extra[self.creator_field] = self.request.user
        instance = serializer.save(**extra)
        audit.record("create", instance, request=self.request)

    def perform_update(self, serializer):
        before = audit.snapshot(serializer.instance)
        instance = serializer.save()
        audit.record("update", instance, request=self.request, before=before)
