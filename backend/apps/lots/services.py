from django.db import transaction
from django.utils import timezone

from apps.accounts import audit
from apps.accounts.exceptions import BusinessRuleError
from apps.deliveries.models import Delivery

from .models import Lot


def add_deliveries(*, lot, user, delivery_ids, request=None):
    with transaction.atomic():
        lot = Lot.objects.select_for_update().get(pk=lot.pk)
        if lot.status != Lot.Status.OPEN:
            raise BusinessRuleError("Deliveries can only be added to an open lot.")
        deliveries = list(Delivery.objects.select_for_update().filter(organization=lot.organization, pk__in=delivery_ids))
        if len(deliveries) != len(set(delivery_ids)):
            raise BusinessRuleError("Some deliveries were not found.", "delivery_ids")
        problems = []
        for d in deliveries:
            if d.status == Delivery.Status.VOID:
                problems.append(f"{d.receipt_no} is void")
            elif d.lot_id and d.lot_id != lot.id:
                problems.append(f"{d.receipt_no} is already in another lot")
            elif d.crop != lot.crop:
                problems.append(f"{d.receipt_no} is {d.crop}, not {lot.crop}")
        if problems:
            raise BusinessRuleError("; ".join(problems), "delivery_ids")
        Delivery.objects.filter(pk__in=[d.pk for d in deliveries]).update(lot=lot)
        audit.record("update", lot, user=user, request=request, after={"added_deliveries": sorted(d.id for d in deliveries)})
    return lot


def remove_deliveries(*, lot, user, delivery_ids, request=None):
    with transaction.atomic():
        lot = Lot.objects.select_for_update().get(pk=lot.pk)
        if lot.status != Lot.Status.OPEN:
            raise BusinessRuleError("Deliveries can only be removed from an open lot.")
        n = Delivery.objects.filter(lot=lot, pk__in=delivery_ids).update(lot=None)
        audit.record("update", lot, user=user, request=request, after={"removed_deliveries": sorted(delivery_ids), "count": n})
    return lot


def set_status(*, lot, user, status, request=None):
    allowed = {Lot.Status.OPEN: {Lot.Status.CLOSED}, Lot.Status.CLOSED: {Lot.Status.OPEN}}
    if status not in allowed.get(lot.status, set()):
        raise BusinessRuleError(f"A {lot.status} lot cannot move to {status}.")
    if status == Lot.Status.CLOSED and not lot.live_deliveries().exists():
        raise BusinessRuleError("An empty lot cannot be closed.")
    before = audit.snapshot(lot)
    lot.status = status
    lot.save(update_fields=["status"])
    audit.record("update", lot, user=user, request=request, before=before)
    return lot


def traceability_rows(lot):
    rows = []
    for d in lot.live_deliveries().select_related("farmer", "collection_point", "clerk").order_by("delivered_at"):
        kg_adj, _ = d.adjustment_totals()
        rows.append(
            {
                "id": d.id,
                "receipt_no": d.receipt_no,
                "farmer_code": d.farmer.farmer_code,
                "farmer_name": d.farmer.full_name,
                "village": d.farmer.village,
                "ward": d.farmer.ward,
                "county": d.farmer.county,
                "delivered_at": timezone.localtime(d.delivered_at),
                "collection_point": d.collection_point.name,
                "variety": d.variety,
                "grade": d.grade,
                "net_kg": d.net_kg + kg_adj,
                "dry_matter_pct": d.dry_matter_pct,
                "maturity_pass": d.maturity_pass,
                "status": d.status,
            }
        )
    return rows
