"""The Android farmer cache: own collection point only, incremental updates,
removals and paging."""

import pytest

from apps.farmers.models import Farmer
from apps.farmers.views import FarmerViewSet

URL = "/api/v1/farmers/lookup/"


def make(org, point, clerk, n, **over):
    data = dict(
        organization=org,
        full_name=f"Farmer {n}",
        national_id=f"9{n:07d}",
        mpesa_phone=f"2547120{n:05d}",
        collection_point=point,
        county="Murang'a",
        consent_data=True,
        created_by=clerk,
    )
    data.update(over)
    return Farmer.objects.create(**data)


def sync(client, since=None, after_id=None):
    params = {}
    if since:
        params = {"updated_since": since, "after_id": after_id or 0}
    r = client.get(URL, params)
    assert r.status_code == 200, r.data
    return r.data


@pytest.mark.django_db
def test_clerk_cache_stays_on_own_point_and_drops_removed(api, org, point, other_point, clerk, owner):
    mine = make(org, point, clerk, 1)
    theirs = make(org, other_point, clerk, 2)
    c = api(clerk)

    first = sync(c)
    assert [f["id"] for f in first["results"]] == [mine.id]
    assert not first["has_more"] and first["removed"] == []

    # A farmer at another point changes: the phone must not receive them.
    theirs.full_name = "Renamed"
    theirs.save()
    # A farmer of mine moves away, another is suspended, a new one registers here.
    moved = make(org, point, clerk, 3)
    suspended = make(org, point, clerk, 4)
    newcomer = make(org, point, clerk, 5)
    moved.collection_point = other_point
    moved.save()
    suspended.status = Farmer.Status.SUSPENDED
    suspended.save()

    upd = sync(c, first["server_time"], first["after_id"])
    ids = [f["id"] for f in upd["results"]]
    assert theirs.id not in ids and newcomer.id in ids
    assert set(upd["removed"]) >= {moved.id, suspended.id, theirs.id}
    assert newcomer.id not in upd["removed"]

    # Owners see every point.
    assert {f["id"] for f in sync(api(owner))["results"]} == {mine.id, theirs.id, moved.id, newcomer.id}


@pytest.mark.django_db
def test_lookup_pages_without_losing_rows(api, org, point, clerk, monkeypatch):
    monkeypatch.setattr(FarmerViewSet, "LOOKUP_PAGE", 3)
    farmers = [make(org, point, clerk, n) for n in range(1, 9)]
    # Give several rows the same updated_at so the (updated_at, id) cursor is tested.
    stamp = farmers[0].updated_at
    Farmer.objects.filter(id__in=[f.id for f in farmers[:5]]).update(updated_at=stamp)
    c = api(clerk)
    seen = []
    page = sync(c)
    seen += [f["id"] for f in page["results"]]
    assert page["has_more"]
    # First full sync pages through with the same cursor parameters.
    while page["has_more"]:
        page = sync(c, page["server_time"], page["after_id"])
        seen += [f["id"] for f in page["results"]]
    assert sorted(seen) == sorted(f.id for f in farmers)
    assert len(seen) == len(set(seen))


@pytest.mark.django_db
def test_lookup_search_reaches_other_points(api, org, point, other_point, clerk):
    theirs = make(org, other_point, clerk, 2, full_name="Akinyi Otieno")
    r = api(clerk).get(URL, {"q": "Akinyi"})
    assert [f["id"] for f in r.data["results"]] == [theirs.id]
    assert api(clerk).get(URL, {"updated_since": "nonsense"}).status_code == 400
