import pytest

from apps.payments.tests.test_payruns import deliver


@pytest.mark.django_db
def test_lot_traceability_and_margin(api, org, clerk, accountant, owner, farmer, prices):
    d1 = deliver(org, clerk, accountant, farmer)
    d2 = deliver(org, clerk, accountant, farmer, gross="60.00", tare="0.00")
    buyer = api(owner).post("/api/v1/buyers/", {"name": "Coast Exporters Ltd", "type": "exporter"}, format="json").data
    lot = (
        api(accountant)
        .post("/api/v1/lots/", {"crop": "avocado", "variety": "hass", "grade": "grade_1_export"}, format="json")
        .data
    )
    assert lot["lot_code"].startswith("LOT-")
    r = api(accountant).post(f"/api/v1/lots/{lot['id']}/add-deliveries/", {"delivery_ids": [d1.id, d2.id]}, format="json")
    assert r.status_code == 200, r.data
    assert r.data["totals"]["net_kg"] == "178.00" and r.data["totals"]["farmers"] == 1

    trace = api(accountant).get(f"/api/v1/lots/{lot['id']}/traceability/").data
    assert len(trace["rows"]) == 2 and trace["rows"][0]["maturity_pass"] is True
    pdf = api(accountant).get(f"/api/v1/lots/{lot['id']}/traceability.pdf")
    assert pdf.status_code == 200 and pdf["Content-Type"] == "application/pdf" and pdf.content[:4] == b"%PDF"

    assert (
        api(accountant)
        .post(
            f"/api/v1/lots/{lot['id']}/sale/",
            {"buyer": buyer["id"], "kg_sold": "175", "price_per_kg": "95", "sold_at": "2026-12-02"},
            format="json",
        )
        .status_code
        == 400
    )
    api(accountant).post(f"/api/v1/lots/{lot['id']}/close/")
    r = api(accountant).post(
        f"/api/v1/lots/{lot['id']}/sale/",
        {"buyer": buyer["id"], "kg_sold": "175", "price_per_kg": "95", "sold_at": "2026-12-02"},
        format="json",
    )
    assert r.status_code == 201, r.data
    detail = api(owner).get(f"/api/v1/lots/{lot['id']}/").data
    assert detail["status"] == "sold"
    assert detail["margin"]["revenue"] == "16625.00"
    assert detail["margin"]["farmer_cost"] == "12460.00"
    assert detail["margin"]["margin"] == "4165.00"


@pytest.mark.django_db
def test_delivery_in_one_lot_only(api, org, clerk, accountant, farmer, prices):
    d = deliver(org, clerk, accountant, farmer)
    a = api(accountant).post("/api/v1/lots/", {"crop": "avocado"}, format="json").data
    b = api(accountant).post("/api/v1/lots/", {"crop": "avocado"}, format="json").data
    api(accountant).post(f"/api/v1/lots/{a['id']}/add-deliveries/", {"delivery_ids": [d.id]}, format="json")
    r = api(accountant).post(f"/api/v1/lots/{b['id']}/add-deliveries/", {"delivery_ids": [d.id]}, format="json")
    assert r.status_code == 400
    m = api(accountant).post("/api/v1/lots/", {"crop": "mango"}, format="json").data
    assert (
        api(accountant).post(f"/api/v1/lots/{m['id']}/add-deliveries/", {"delivery_ids": [d.id]}, format="json").status_code
        == 400
    )
