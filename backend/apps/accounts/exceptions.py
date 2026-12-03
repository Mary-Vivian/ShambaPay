from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import exceptions, status
from rest_framework.response import Response
from rest_framework.views import exception_handler as drf_exception_handler


class BusinessRuleError(exceptions.APIException):
    """A request that is well-formed but breaks a rule (e.g. approving your own pay run)."""

    status_code = status.HTTP_400_BAD_REQUEST
    default_code = "business_rule"

    def __init__(self, detail, field=None):
        if field:
            detail = {field: [detail]}
        else:
            detail = {"detail": detail}
        super().__init__(detail)


class ForbiddenRule(exceptions.PermissionDenied):
    pass


def exception_handler(exc, context):
    if isinstance(exc, DjangoValidationError):
        detail = exc.message_dict if hasattr(exc, "message_dict") else {"detail": exc.messages}
        return Response(detail, status=status.HTTP_400_BAD_REQUEST)
    if isinstance(exc, PermissionError):
        return Response({"detail": str(exc)}, status=status.HTTP_403_FORBIDDEN)
    return drf_exception_handler(exc, context)
