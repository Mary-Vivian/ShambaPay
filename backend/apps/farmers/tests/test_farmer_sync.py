"""Farmers registered offline on the Android app and uploaded later."""

import uuid

import pytest

from apps.accounts.models import AuditLog
from apps.farmers.models import Farmer

URL = "/api/v1/farmers/sync/"


def item(**over):
    data = {
        "client_uuid": str(uuid.uuid4()),
        "full_name": "Njeri Wambui",
        "national_id": "31234567",
        "mpesa_phone": "0722 555 111",
        "village": "Kiharu",
        "county": "Murang'a",
        "crops": ["avocado"],
        "consent_data": True,
        "consent_sms": True,
    }
    data.update(over)
    return data


@pytest.mark.django_db
def test_offline_registration_is_created_once(api, clerk, point):
    a = item()
    r = api(clerk).post(URL, {"farmers": [a]}, format="json")
    assert r.status_code == 200, r.data
    res = r.data["results"][0]
    assert res["result"] == "created" and res["farmer"]["farmer_code"].startswith("FM-")
    f = Farmer.objects.get()
    assert f.collection_point == point and f.mpesa_phone == "254722555111" and str(f.client_uuid) == a["client_uuid"]
    assert AuditLog.objects.filter(action="create", entity="farmers").exists()

    # Retried upload after a dropped connection.
    again = api(clerk).post(URL, {"farmers": [a]}, format="json").data["results"][0]
    assert again["result"] == "duplicate" and again["farmer"]["id"] == f.id
    assert Farmer.objects.count() == 1


@pytest.mark.django_db
def test_already_registered_farmer_is_matched_not_duplicated(api, clerk, other_clerk, farmer):
    # Same person registered at another point: same national ID and phone.
    same = item(national_id=farmer.national_id, mpesa_phone=farmer.mpesa_phone)
    res = api(other_clerk).post(URL, {"farmers": [same]}, format="json").data["results"][0]
    assert res["result"] == "matched" and res["farmer"]["farmer_code"] == farmer.farmer_code
    # Only the phone matches: a real conflict the clerk must fix.
    clash = item(mpesa_phone=farmer.mpesa_phone)
    res = api(clerk).post(URL, {"farmers": [clash]}, format="json").data["results"][0]
    assert res["result"] == "error" and "mpesa_phone" in res["errors"]
    assert Farmer.objects.count() == 1


@pytest.mark.django_db
def test_sync_validates_each_item(api, clerk, accountant):
    r = api(clerk).post(
        URL,
        {"farmers": [item(consent_data=False), item(client_uuid="nope"), item(national_id="38887777", mpesa_phone="0733000111")]},
        format="json",
    )
    results = [x["result"] for x in r.data["results"]]
    assert results == ["error", "error", "created"]
    assert "consent_data" in r.data["results"][0]["errors"]
    assert r.data["summary"]["created"] == 1
    assert api(accountant).post(URL, {"farmers": [item()]}, format="json").status_code == 403
    assert api(clerk).post(URL, {"farmers": []}, format="json").status_code == 400


@pytest.mark.django_db
def test_owner_upload_uses_the_only_collection_point(api, owner, point):
    # An owner signed in on the phone has no collection point of their own.
    res = api(owner).post(URL, {"farmers": [item()]}, format="json").data["results"][0]
    assert res["result"] == "created", res
    assert Farmer.objects.get().collection_point == point


@pytest.mark.django_db
def test_owner_upload_names_the_point_when_there_are_several(api, owner, point, other_point):
    res = api(owner).post(URL, {"farmers": [item()]}, format="json").data["results"][0]
    assert res["result"] == "error" and "Choose the collection point" in res["errors"]["collection_point"][0]
    # The phone sends the point the owner picked.
    res = api(owner).post(URL, {"farmers": [item(collection_point=other_point.id)]}, format="json").data["results"][0]
    assert res["result"] == "created", res
    assert Farmer.objects.get().collection_point == other_point
