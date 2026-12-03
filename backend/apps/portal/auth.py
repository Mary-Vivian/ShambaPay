from django.conf import settings
from django.core import signing
from rest_framework import authentication, exceptions

from apps.farmers.models import Farmer

SALT = "shambapay.portal"


class PortalFarmer:
    """Wraps a Farmer so DRF treats it as an authenticated principal with no staff role."""

    is_authenticated = True
    is_active = True
    role = "farmer"
    organization_id = None

    def __init__(self, farmer):
        self.farmer = farmer


def issue_token(farmer):
    return signing.dumps({"f": farmer.id, "o": farmer.organization_id}, salt=SALT)


class PortalTokenAuthentication(authentication.BaseAuthentication):
    keyword = "Farmer"

    def authenticate(self, request):
        header = authentication.get_authorization_header(request).decode()
        if not header.startswith(f"{self.keyword} "):
            return None
        token = header.split(" ", 1)[1].strip()
        try:
            data = signing.loads(token, salt=SALT, max_age=settings.PORTAL_TOKEN_MAX_AGE_SECONDS)
        except signing.BadSignature as exc:
            raise exceptions.AuthenticationFailed("Session expired. Request a new code.") from exc
        farmer = Farmer.objects.filter(pk=data["f"], organization_id=data["o"], status=Farmer.Status.ACTIVE).first()
        if farmer is None:
            raise exceptions.AuthenticationFailed("Unknown farmer.")
        return PortalFarmer(farmer), token

    def authenticate_header(self, request):
        return self.keyword
