import re

import pytest
from rest_framework.test import APIClient

from apps.notifications.models import SmsLog
from apps.payments.tests.test_payruns import deliver


@pytest.mark.django_db
def test_farmer_signs_in_with_sms_code_and_sees_only_own_statement(
    org, clerk, accountant, farmer, prices, django_capture_on_commit_callbacks
):
    deliver(org, clerk, accountant, farmer)
    c = APIClient()
    with django_capture_on_commit_callbacks(execute=True):
        r = c.post("/api/v1/portal/request-code/", {"organization": org.slug, "phone": "0712345678"}, format="json")
    assert r.status_code == 200
    code = re.search(r"code: (\d{6})", SmsLog.objects.get(purpose="portal_otp").message).group(1)
    assert (
        c.post(
            "/api/v1/portal/verify/",
            {"organization": org.slug, "phone": "0712345678", "code": "000000" if code != "000000" else "111111"},
            format="json",
        ).status_code
        == 400
    )
    r = c.post("/api/v1/portal/verify/", {"organization": org.slug, "phone": "0712345678", "code": code}, format="json")
    assert r.status_code == 200
    token = r.data["token"]
    # The code is single use.
    assert (
        c.post(
            "/api/v1/portal/verify/", {"organization": org.slug, "phone": "0712345678", "code": code}, format="json"
        ).status_code
        == 400
    )
    c.credentials(HTTP_AUTHORIZATION=f"Farmer {token}")
    st = c.get("/api/v1/portal/statement/")
    assert st.status_code == 200 and st.data["balance"] == "8260.00"
    assert st.data["farmer"]["farmer_code"] == farmer.farmer_code
    # A farmer token is useless on staff endpoints.
    assert c.get("/api/v1/farmers/").status_code == 401


@pytest.mark.django_db
def test_unknown_phone_gets_same_answer(org):
    c = APIClient()
    r = c.post("/api/v1/portal/request-code/", {"organization": org.slug, "phone": "0799000111"}, format="json")
    assert r.status_code == 200 and not SmsLog.objects.exists()
