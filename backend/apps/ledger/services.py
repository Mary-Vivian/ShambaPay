from datetime import date
from decimal import Decimal

from django.db import transaction
from django.db.models import Sum
from django.utils import timezone

from apps.accounts import audit

from .models import LedgerEntry


def add_manual_entry(*, organization, user, farmer, entry_type, amount, reason, category="other", entry_date=None, request=None):
    with transaction.atomic():
        entry = LedgerEntry.objects.create(
            organization=organization,
            farmer=farmer,
            entry_type=entry_type,
            amount=-abs(Decimal(amount)),
            entry_date=entry_date or timezone.localdate(),
            ref_type=f"manual:{category}",
            note=reason,
            created_by=user,
        )
        audit.record("create", entry, user=user, request=request)
    return entry


def statement(farmer, start: date, end: date):
    """Opening balance, every entry in the window, totals by type and closing balance."""
    entries = LedgerEntry.objects.filter(farmer=farmer)
    opening = entries.filter(entry_date__lt=start).aggregate(t=Sum("amount"))["t"] or Decimal("0.00")
    window = list(
        entries.filter(entry_date__gte=start, entry_date__lte=end)
        .select_related("pay_run", "created_by")
        .order_by("entry_date", "id")
    )
    totals = {t: Decimal("0.00") for t in LedgerEntry.Type.values}
    running = opening
    rows = []
    for e in window:
        totals[e.entry_type] += e.amount
        running += e.amount
        rows.append({"entry": e, "running_balance": running})
    return {
        "farmer": farmer,
        "start": start,
        "end": end,
        "opening_balance": opening,
        "rows": rows,
        "totals": totals,
        "closing_balance": running,
    }
