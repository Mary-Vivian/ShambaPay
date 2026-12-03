from datetime import timedelta
from decimal import Decimal

import pytest
from django.db import connection
from django.utils import timezone

from apps.deliveries.models import Delivery
from apps.ledger.models import LedgerEntry, balance
from apps.notifications.models import SmsLog
from apps.pricing.models import PriceListEntry

URL = "/api/v1/deliveries/"


@pytest.mark.django_db
def test_worked_example_from_spec(api, clerk, farmer, prices, payload, django_capture_on_commit_callbacks):
    with django_capture_on_commit_callbacks(execute=True):
        r = api(clerk).post(URL, payload(), format="json")
    assert r.status_code == 201, r.data
    assert r.data["net_kg"] == "118.00"
    assert r.data["price_per_kg"] == "70.00"
    assert r.data["amount"] == "8260.00"
    assert r.data["status"] == "recorded"
    today = timezone.localtime(timezone.now() - timedelta(hours=1)).strftime("%Y%m%d")
    assert r.data["receipt_no"] == f"D-{today}-0001"
    sms = SmsLog.objects.get(purpose="delivery_receipt")
    assert sms.status == SmsLog.Status.SENT and "8,260.00" in sms.message
    # Nothing is owed until the delivery is approved.
    assert balance(farmer) == 0


@pytest.mark.django_db
def test_client_never_sets_price_or_amount(api, clerk, farmer, prices, payload):
    r = api(clerk).post(URL, payload(price_per_kg="999", amount="1"), format="json")
    assert r.data["amount"] == "8260.00"


@pytest.mark.django_db
def test_uses_price_in_force_on_delivery_date(api, clerk, owner, org, farmer, prices, payload):
    PriceListEntry.objects.create(
        organization=org,
        crop="avocado",
        variety="hass",
        grade="grade_1_export",
        price_per_kg=Decimal("80.00"),
        effective_from=timezone.localdate(),
        set_by=owner,
    )
    old = api(clerk).post(URL, payload(delivered_at=(timezone.now() - timedelta(days=2)).isoformat()), format="json")
    new = api(clerk).post(URL, payload(delivered_at=timezone.now().isoformat()), format="json")
    assert old.data["price_per_kg"] == "70.00"
    assert new.data["price_per_kg"] == "80.00"


@pytest.mark.django_db
def test_validation_errors(api, clerk, farmer, prices, payload):
    assert api(clerk).post(URL, payload(tare_kg="130"), format="json").status_code == 400
    r = api(clerk).post(URL, payload(dry_matter_pct=None, maturity_pass=None), format="json")
    assert r.status_code == 400 and "dry_matter_pct" in r.data
    r = api(clerk).post(URL, payload(grade="grade_9"), format="json")
    assert r.status_code == 400 and "grade" in r.data
    r = api(clerk).post(URL, payload(farmer="FM-999999"), format="json")
    assert r.status_code == 400 and "farmer" in r.data
    r = api(clerk).post(URL, payload(delivered_at=(timezone.now() + timedelta(days=1)).isoformat()), format="json")
    assert r.status_code == 400


@pytest.mark.django_db
def test_same_client_uuid_returns_existing(api, clerk, farmer, prices, payload):
    p = payload()
    first = api(clerk).post(URL, p, format="json")
    second = api(clerk).post(URL, p, format="json")
    assert first.status_code == 201 and second.status_code == 200
    assert first.data["id"] == second.data["id"]
    assert Delivery.objects.count() == 1


@pytest.mark.django_db
def test_offline_sync_twenty_deliveries_without_duplicates(api, clerk, farmer, prices, payload):
    """Phase 2 'done when': 20 offline deliveries sync with no duplicates, even if uploaded twice."""
    batch = [payload(gross_kg=str(50 + i)) for i in range(20)]
    r1 = api(clerk).post(f"{URL}sync/", {"deliveries": batch}, format="json")
    assert r1.data["summary"] == {"created": 20, "duplicate": 0, "error": 0}
    r2 = api(clerk).post(f"{URL}sync/", {"deliveries": batch + [payload(farmer="nobody")]}, format="json")
    assert r2.data["summary"] == {"created": 0, "duplicate": 20, "error": 1}
    assert Delivery.objects.count() == 20
    assert set(Delivery.objects.values_list("source", flat=True)) == {"android"}


@pytest.mark.django_db
def test_approve_creates_credit_and_locks(api, clerk, accountant, farmer, prices, payload):
    d = api(clerk).post(URL, payload(), format="json").data
    r = api(accountant).post(f"{URL}{d['id']}/approve/")
    assert r.status_code == 200 and r.data["status"] == "approved"
    assert balance(farmer) == Decimal("8260.00")
    assert api(accountant).post(f"{URL}{d['id']}/approve/").status_code == 400
    assert api(clerk).post(f"{URL}{d['id']}/void/", {"reason": "typo"}, format="json").status_code == 400


@pytest.mark.django_db
def test_clerk_cannot_approve_and_recorder_cannot_approve_own(api, clerk, owner, farmer, prices, payload):
    d = api(clerk).post(URL, payload(), format="json").data
    assert api(clerk).post(f"{URL}{d['id']}/approve/").status_code == 403
    own = api(owner).post(URL, payload(), format="json").data
    assert api(owner).post(f"{URL}{own['id']}/approve/").status_code == 400


@pytest.mark.django_db
def test_adjustment_is_a_new_signed_entry(api, clerk, accountant, farmer, prices, payload):
    d = api(clerk).post(URL, payload(), format="json").data
    api(accountant).post(f"{URL}{d['id']}/approve/")
    r = api(accountant).post(f"{URL}{d['id']}/adjust/", {"kg_delta": "-3", "reason": "Scale was off by 3 kg"}, format="json")
    assert r.status_code == 201, r.data
    assert r.data["amount_delta"] == "-210.00"
    assert balance(farmer) == Decimal("8050.00")
    detail = api(accountant).get(f"{URL}{d['id']}/").data
    assert detail["net_kg"] == "118.00"  # original untouched
    assert detail["adjusted_net_kg"] == "115.00"
    assert detail["adjusted_amount"] == "8050.00"
    assert LedgerEntry.objects.filter(entry_type="adjustment").count() == 1
    assert api(clerk).post(f"{URL}{d['id']}/adjust/", {"kg_delta": "-3", "reason": "x"}, format="json").status_code == 403


@pytest.mark.django_db
def test_void_recorded_delivery(api, clerk, other_clerk, farmer, prices, payload):
    d = api(clerk).post(URL, payload(), format="json").data
    assert api(other_clerk).post(f"{URL}{d['id']}/void/", {"reason": "x"}, format="json").status_code == 404
    r = api(clerk).post(f"{URL}{d['id']}/void/", {"reason": "Entered wrong farmer"}, format="json")
    assert r.data["status"] == "void"


@pytest.mark.django_db
def test_clerk_only_sees_own_collection_point(api, clerk, other_clerk, farmer, prices, payload):
    api(clerk).post(URL, payload(), format="json")
    assert api(clerk).get(URL).data["count"] == 1
    assert api(other_clerk).get(URL).data["count"] == 0


@pytest.mark.django_db
def test_accountant_cannot_record(api, accountant, farmer, prices, payload):
    assert api(accountant).post(URL, payload(), format="json").status_code == 403


@pytest.mark.django_db
def test_ledger_rows_cannot_be_changed(api, clerk, accountant, farmer, prices, payload):
    d = api(clerk).post(URL, payload(), format="json").data
    api(accountant).post(f"{URL}{d['id']}/approve/")
    entry = LedgerEntry.objects.get()
    with pytest.raises(PermissionError):
        entry.save()
    with pytest.raises(PermissionError):
        entry.delete()
    if connection.vendor == "postgresql":
        from django.db import transaction
        from django.db.utils import DatabaseError

        with pytest.raises(DatabaseError), transaction.atomic():
            with connection.cursor() as cur:
                cur.execute("UPDATE ledger_entries SET amount = 1 WHERE id = %s", [entry.id])


@pytest.mark.django_db
def test_bulk_approve(api, clerk, accountant, farmer, prices, payload):
    ids = [api(clerk).post(URL, payload(), format="json").data["id"] for _ in range(3)]
    r = api(accountant).post(f"{URL}approve-bulk/", {"ids": ids}, format="json")
    assert sorted(r.data["approved"]) == sorted(ids)
    assert balance(farmer) == Decimal("24780.00")
