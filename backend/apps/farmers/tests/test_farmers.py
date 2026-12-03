import pytest

from apps.accounts.models import AuditLog
from apps.farmers.models import Farmer

URL = "/api/v1/farmers/"


def body(**over):
    data = {
        "full_name": "Kamau Mwangi",
        "national_id": "23456789",
        "mpesa_phone": "0722 123 456",
        "village": "Kiharu",
        "ward": "Mugoiri",
        "county": "Murang'a",
        "farm_size_acres": "1.50",
        "crops": ["Avocado", "mango"],
        "group_name": "Mugoiri SHG",
        "consent_data": True,
        "consent_sms": True,
    }
    data.update(over)
    return data


@pytest.mark.django_db
def test_clerk_registers_farmer_with_code_and_normalised_phone(api, clerk, point):
    r = api(clerk).post(URL, body(collection_point=point.id), format="json")
    assert r.status_code == 201, r.data
    assert r.data["farmer_code"] == "FM-000001"
    assert r.data["mpesa_phone"] == "254722123456"
    assert r.data["crops"] == ["avocado", "mango"]
    assert AuditLog.objects.filter(entity="farmers", action="create").count() == 1
    r2 = api(clerk).post(URL, body(collection_point=point.id, national_id="34567890", mpesa_phone="0110123456"), format="json")
    assert r2.data["farmer_code"] == "FM-000002"
    assert r2.data["mpesa_phone"] == "254110123456"


@pytest.mark.django_db
@pytest.mark.parametrize("phone", ["0812345678", "25471234567", "12345", "+1 202 555 0100"])
def test_rejects_bad_phone(api, clerk, point, phone):
    r = api(clerk).post(URL, body(collection_point=point.id, mpesa_phone=phone), format="json")
    assert r.status_code == 400
    assert "mpesa_phone" in r.data


@pytest.mark.django_db
def test_rejects_duplicate_id_and_phone(api, clerk, point, farmer):
    r = api(clerk).post(
        URL, body(collection_point=point.id, national_id=farmer.national_id, mpesa_phone=farmer.mpesa_phone), format="json"
    )
    assert r.status_code == 400
    assert "national_id" in r.data and "mpesa_phone" in r.data


@pytest.mark.django_db
def test_requires_data_consent(api, clerk, point):
    r = api(clerk).post(URL, body(collection_point=point.id, consent_data=False), format="json")
    assert r.status_code == 400 and "consent_data" in r.data


@pytest.mark.django_db
def test_clerk_cannot_register_at_other_point_or_see_other_points(api, clerk, other_clerk, other_point, farmer):
    r = api(clerk).post(URL, body(collection_point=other_point.id), format="json")
    assert r.status_code == 400
    assert api(other_clerk).get(URL).data["count"] == 0
    assert api(clerk).get(URL).data["count"] == 1


@pytest.mark.django_db
def test_search_by_code_phone_and_name(api, owner, farmer):
    for q in ["FM-000001", "0712345678", "wanjiru", "1"]:
        r = api(owner).get(URL, {"q": q})
        assert r.data["count"] == 1, q


@pytest.mark.django_db
def test_accountant_cannot_register_farmers(api, accountant, point):
    assert api(accountant).post(URL, body(collection_point=point.id), format="json").status_code == 403


@pytest.mark.django_db
def test_clerk_cannot_suspend(api, clerk, owner, farmer):
    assert api(clerk).patch(f"{URL}{farmer.id}/", {"status": "suspended"}, format="json").status_code == 403
    assert api(owner).patch(f"{URL}{farmer.id}/", {"status": "suspended"}, format="json").status_code == 200
    farmer.refresh_from_db()
    assert farmer.status == Farmer.Status.SUSPENDED
