from datetime import timedelta
from decimal import Decimal

import pytest
from django.utils import timezone

from apps.ledger import services as lsvc
from apps.payments.tests.test_payruns import deliver


@pytest.mark.django_db
def test_statement_json_csv_pdf(api, org, clerk, accountant, farmer, prices):
    deliver(org, clerk, accountant, farmer)
    lsvc.add_manual_entry(
        organization=org, user=accountant, farmer=farmer, entry_type="advance", amount=Decimal("1000"), reason="Advance"
    )
    url = f"/api/v1/farmers/{farmer.id}/statement/"
    r = api(accountant).get(url)
    assert r.data["closing_balance"] == "7260.00"
    assert r.data["totals"]["advance"] == "-1000.00"
    csv = api(accountant).get(url, {"format": "csv"})
    assert csv["Content-Type"].startswith("text/csv") and b"closing_balance" in csv.content
    pdf = api(accountant).get(url, {"format": "pdf"})
    assert pdf.content[:4] == b"%PDF"
    assert api(clerk).get(url).status_code == 403


@pytest.mark.django_db
def test_daily_collection_and_dashboard(api, org, clerk, accountant, owner, farmer, prices):
    d = deliver(org, clerk, accountant, farmer, days_ago=0)
    day = timezone.localtime(d.delivered_at).date()
    r = api(owner).get("/api/v1/reports/daily-collection/", {"date": str(day)})
    assert r.data["totals"]["net_kg"] == "118.00" and r.data["totals"]["amount"] == "8260.00"
    csv = api(owner).get("/api/v1/reports/daily-collection/", {"date": str(day), "format": "csv"})
    assert b"Kangema" in csv.content
    dash = api(owner).get("/api/v1/reports/dashboard/").data
    assert len(dash["series"]) == 30 and dash["total_owed"] == "8260.00"
    clerk_dash = api(clerk).get("/api/v1/reports/dashboard/").data
    assert "total_owed" not in clerk_dash
    assert api(clerk).get("/api/v1/reports/payments.csv").status_code == 403
    assert api(accountant).get("/api/v1/reports/payments.csv").status_code == 200


@pytest.mark.django_db
def test_audit_log_records_actions(api, org, clerk, accountant, owner, farmer, prices):
    deliver(org, clerk, accountant, farmer)
    r = api(owner).get("/api/v1/audit-logs/", {"entity": "deliveries"})
    actions = {row["action"] for row in r.data["results"]}
    assert {"create", "approve"} <= actions


@pytest.mark.django_db
def test_dashboard_forecasts_the_next_pay_run(api, org, clerk, accountant, owner, farmer, prices):
    from apps.payments import services as psvc

    deliver(org, clerk, accountant, farmer)  # 8,260 approved
    lsvc.add_manual_entry(
        organization=org, user=accountant, farmer=farmer, entry_type="advance", amount=Decimal("1000"), reason="Seedlings"
    )
    data = api(owner).get("/api/v1/reports/dashboard/").data
    assert data["next_pay_run"]["amount"] == "7260.00" and data["next_pay_run"]["farmers"] == 1
    # Matches what a real pay run would send.
    run = psvc.create_pay_run(
        organization=org, user=accountant, period_start=timezone.localdate() - timedelta(days=7), period_end=timezone.localdate()
    )
    assert run.total == Decimal("7260.00")
    # Money in the open draft is reserved, so nothing more is forecast.
    assert api(owner).get("/api/v1/reports/dashboard/").data["next_pay_run"]["amount"] == "0.00"
    assert "next_pay_run" not in api(clerk).get("/api/v1/reports/dashboard/").data
