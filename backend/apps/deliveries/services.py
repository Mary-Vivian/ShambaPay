import uuid
from datetime import timedelta
from decimal import Decimal

from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.accounts import audit
from apps.accounts.exceptions import BusinessRuleError
from apps.accounts.models import Sequence
from apps.common.money import kes, q2
from apps.ledger.models import LedgerEntry
from apps.notifications.messages import render
from apps.notifications.services import queue_sms
from apps.pricing.models import price_for

from .models import Delivery, DeliveryAdjustment

AVOCADO = "avocado"
MAX_OFFLINE_AGE = timedelta(days=14)
CLOCK_SKEW = timedelta(minutes=10)


def _label(value):
    return value.replace("_", " ").title() if value else ""


def next_receipt_no(organization, when):
    day = timezone.localtime(when).strftime("%Y%m%d")
    number = Sequence.next_value(organization, f"receipt:{day}")
    return f"D-{day}-{number:04d}"


def receipt_sms(delivery):
    when = timezone.localtime(delivery.delivered_at).strftime("%d/%m %H:%M")
    crop = " ".join(filter(None, [_label(delivery.variety), _label(delivery.crop)]))
    return render(
        "delivery_receipt",
        delivery.farmer,
        sig=delivery.organization.sms_signature,
        no=delivery.receipt_no,
        when=when,
        produce=f"{crop} {_label(delivery.grade)}",
        kg=delivery.net_kg,
        price=delivery.price_per_kg,
        amount=kes(delivery.amount),
    )


def record_delivery(*, organization, user, data, source=Delivery.Source.WEB, request=None):
    """Validate, price and save one delivery. `data` is already field-validated by
    DeliveryInputSerializer: farmer (instance), crop, variety, grade, gross_kg, tare_kg,
    crate_count, dry_matter_pct, maturity_pass, delivered_at, client_uuid, collection_point."""
    farmer = data["farmer"]
    if farmer.status != farmer.Status.ACTIVE:
        raise BusinessRuleError("This farmer is suspended and cannot deliver.", "farmer")

    now = timezone.now()
    delivered_at = data.get("delivered_at") or now
    if delivered_at > now + CLOCK_SKEW:
        raise BusinessRuleError("Delivery time is in the future.", "delivered_at")
    if delivered_at < now - MAX_OFFLINE_AGE:
        raise BusinessRuleError(
            "Deliveries older than 14 days must be entered by the accountant as an adjustment.", "delivered_at"
        )

    if user.role == "clerk":
        point = user.collection_point
    else:
        point = data.get("collection_point") or farmer.collection_point

    gross = Decimal(data["gross_kg"])
    tare = Decimal(data.get("tare_kg") or 0)
    net = q2(gross - tare)
    if net <= 0:
        raise BusinessRuleError("Tare must be less than gross weight.", "tare_kg")

    crop, variety, grade = data["crop"], data.get("variety") or "", data["grade"]
    if crop == AVOCADO and (data.get("dry_matter_pct") is None or data.get("maturity_pass") is None):
        raise BusinessRuleError("Avocado deliveries need dry matter % and a maturity pass/fail result.", "dry_matter_pct")

    price = price_for(organization, crop, variety, grade, timezone.localtime(delivered_at).date())
    if price is None:
        raise BusinessRuleError(
            f"No price is set for {crop}/{variety or '-'}/{grade} on {timezone.localtime(delivered_at).date()}.", "grade"
        )

    with transaction.atomic():
        delivery = Delivery.objects.create(
            organization=organization,
            receipt_no=next_receipt_no(organization, delivered_at),
            farmer=farmer,
            collection_point=point,
            clerk=user,
            crop=crop,
            variety=variety,
            grade=grade,
            crate_count=data.get("crate_count") or 0,
            gross_kg=gross,
            tare_kg=tare,
            net_kg=net,
            price_entry=price,
            price_per_kg=price.price_per_kg,
            amount=q2(net * price.price_per_kg),
            dry_matter_pct=data.get("dry_matter_pct"),
            maturity_pass=data.get("maturity_pass"),
            delivered_at=delivered_at,
            client_uuid=data["client_uuid"],
            source=source,
        )
        audit.record("create", delivery, user=user, request=request)
        queue_sms(
            organization=organization,
            farmer=farmer,
            phone=farmer.mpesa_phone,
            message=receipt_sms(delivery),
            purpose="delivery_receipt",
            ref=("delivery", delivery.id),
        )
    return delivery


def sync_batch(*, organization, user, items, request=None):
    """Offline upload. Each item is applied in its own savepoint; a client_uuid that
    already exists returns the stored delivery instead of creating a second one."""
    from .serializers import DeliveryInputSerializer, DeliverySerializer

    results = []
    for raw in items:
        client_uuid = str(raw.get("client_uuid", "")) if isinstance(raw, dict) else ""
        try:
            existing = Delivery.objects.filter(client_uuid=uuid.UUID(client_uuid)).first()
        except ValueError:
            existing = None
        if existing:
            if existing.organization_id != organization.id:
                results.append({"client_uuid": client_uuid, "result": "error", "errors": {"client_uuid": ["Already used."]}})
            else:
                results.append({"client_uuid": client_uuid, "result": "duplicate", "delivery": DeliverySerializer(existing).data})
            continue
        ser = DeliveryInputSerializer(data=raw, context={"organization": organization, "user": user})
        if not ser.is_valid():
            results.append({"client_uuid": client_uuid, "result": "error", "errors": ser.errors})
            continue
        try:
            with transaction.atomic():
                delivery = record_delivery(
                    organization=organization, user=user, data=ser.validated_data, source=Delivery.Source.ANDROID, request=request
                )
            results.append({"client_uuid": client_uuid, "result": "created", "delivery": DeliverySerializer(delivery).data})
        except IntegrityError:
            existing = Delivery.objects.filter(client_uuid=client_uuid).first()
            if existing:
                results.append({"client_uuid": client_uuid, "result": "duplicate", "delivery": DeliverySerializer(existing).data})
            else:
                raise
        except BusinessRuleError as exc:
            results.append({"client_uuid": client_uuid, "result": "error", "errors": exc.detail})
    return results


def approve_delivery(*, delivery, user, request=None):
    with transaction.atomic():
        delivery = Delivery.objects.select_for_update().get(pk=delivery.pk)
        if delivery.status != Delivery.Status.RECORDED:
            raise BusinessRuleError(f"Only recorded deliveries can be approved; this one is {delivery.status}.")
        if delivery.clerk_id == user.id:
            raise BusinessRuleError("You cannot approve a delivery you recorded yourself.")
        delivery.status = Delivery.Status.APPROVED
        delivery.approved_by = user
        delivery.approved_at = timezone.now()
        delivery.save(update_fields=["status", "approved_by", "approved_at"])
        LedgerEntry.objects.create(
            organization=delivery.organization,
            farmer=delivery.farmer,
            entry_type=LedgerEntry.Type.DELIVERY_CREDIT,
            amount=delivery.amount,
            entry_date=timezone.localtime(delivery.delivered_at).date(),
            ref_type="delivery",
            ref_id=str(delivery.id),
            note=f"{delivery.receipt_no} {delivery.net_kg} kg @ {delivery.price_per_kg}",
            created_by=user,
        )
        audit.record("approve", delivery, user=user, request=request)
    return delivery


def void_delivery(*, delivery, user, reason, request=None):
    with transaction.atomic():
        delivery = Delivery.objects.select_for_update().get(pk=delivery.pk)
        if delivery.status != Delivery.Status.RECORDED:
            raise BusinessRuleError("Approved deliveries are locked. Use an adjustment instead.")
        if user.role == "clerk" and delivery.clerk_id != user.id:
            raise PermissionError("Clerks can only void deliveries they recorded.")
        before = audit.snapshot(delivery)
        delivery.status = Delivery.Status.VOID
        delivery.voided_by = user
        delivery.voided_at = timezone.now()
        delivery.void_reason = reason
        delivery.lot = None
        delivery.save(update_fields=["status", "voided_by", "voided_at", "void_reason", "lot"])
        audit.record("void", delivery, user=user, request=request, before=before)
        queue_sms(
            organization=delivery.organization,
            farmer=delivery.farmer,
            phone=delivery.farmer.mpesa_phone,
            message=render(
                "delivery_void",
                delivery.farmer,
                sig=delivery.organization.sms_signature,
                no=delivery.receipt_no,
                reason=reason[:80],
            ),
            purpose="delivery_void",
            ref=("delivery", delivery.id),
        )
    return delivery


def adjust_delivery(*, delivery, user, reason, kg_delta=None, amount_delta=None, request=None):
    """Signed correction. A kg change is priced at the delivery's original price."""
    if not kg_delta and not amount_delta:
        raise BusinessRuleError("Give a kg_delta or an amount_delta.")
    with transaction.atomic():
        delivery = Delivery.objects.select_for_update().get(pk=delivery.pk)
        if delivery.status != Delivery.Status.APPROVED:
            raise BusinessRuleError("Only approved deliveries take adjustments. Void a recorded delivery instead.")
        kg_delta = q2(kg_delta or 0)
        amount = q2(amount_delta) if amount_delta else q2(kg_delta * delivery.price_per_kg)
        if amount == 0:
            raise BusinessRuleError("The adjustment works out to KES 0.00.")
        kg_total, amount_total = delivery.adjustment_totals()
        if delivery.net_kg + kg_total + kg_delta < 0:
            raise BusinessRuleError("The adjustment would take net weight below zero.", "kg_delta")
        if delivery.amount + amount_total + amount < 0:
            raise BusinessRuleError("The adjustment would take the delivery value below zero.", "amount_delta")
        entry = LedgerEntry.objects.create(
            organization=delivery.organization,
            farmer=delivery.farmer,
            entry_type=LedgerEntry.Type.ADJUSTMENT,
            amount=amount,
            entry_date=timezone.localdate(),
            ref_type="delivery",
            ref_id=str(delivery.id),
            note=f"{delivery.receipt_no}: {reason}"[:255],
            created_by=user,
        )
        adj = DeliveryAdjustment.objects.create(
            organization=delivery.organization,
            delivery=delivery,
            kg_delta=kg_delta,
            amount_delta=amount,
            reason=reason,
            ledger_entry=entry,
            created_by=user,
        )
        audit.record("adjust", adj, user=user, request=request)
        sign = "+" if amount > 0 else "-"
        queue_sms(
            organization=delivery.organization,
            farmer=delivery.farmer,
            phone=delivery.farmer.mpesa_phone,
            message=render(
                "delivery_adjustment",
                delivery.farmer,
                sig=delivery.organization.sms_signature,
                no=delivery.receipt_no,
                kg=f"{kg_delta:+}",
                amount=f"{sign}{kes(abs(amount))}",
                reason=reason[:60],
            ),
            purpose="delivery_adjustment",
            ref=("delivery", delivery.id),
        )
    return adj
