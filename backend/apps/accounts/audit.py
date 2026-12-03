import json
from decimal import Decimal

from django.core.serializers.json import DjangoJSONEncoder
from django.forms.models import model_to_dict

from .models import AuditLog


def snapshot(instance, exclude=("password",)):
    """JSON-safe dict of a model instance for the before/after columns."""
    if instance is None:
        return None
    data = model_to_dict(instance)
    for key in exclude:
        data.pop(key, None)
    return json.loads(json.dumps(data, cls=DjangoJSONEncoder))


def client_ip(request):
    if request is None:
        return None
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR")


def record(action, instance, *, user=None, request=None, before=None, after=None, organization=None):
    if request is not None and user is None and getattr(request, "user", None) and request.user.is_authenticated:
        user = request.user
    org = organization or getattr(instance, "organization", None) or getattr(user, "organization", None)
    if after is None and action in {"create", "update", "approve", "void", "adjust", "execute"}:
        after = snapshot(instance)
    return AuditLog.objects.create(
        organization=org,
        user=user if getattr(user, "pk", None) else None,
        action=action,
        entity=instance._meta.db_table,
        entity_id=str(instance.pk),
        before=before,
        after=after,
        ip=client_ip(request),
    )


def money(value):
    return str(Decimal(value).quantize(Decimal("0.01")))
