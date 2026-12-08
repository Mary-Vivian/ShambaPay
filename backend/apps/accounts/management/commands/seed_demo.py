"""Fake data for demos and the portfolio. Every name, ID and phone number here is invented."""

import random
import time
import uuid
from datetime import timedelta
from decimal import Decimal

from django.core.management.base import BaseCommand
from django.db import DEFAULT_DB_ALIAS, OperationalError, connections, transaction
from django.db.migrations.executor import MigrationExecutor
from django.utils import timezone

from apps.accounts.models import CollectionPoint, Organization, User
from apps.deliveries import services as delivery_services
from apps.farmers.models import Farmer
from apps.ledger import services as ledger_services
from apps.pricing.models import PriceListEntry

PASSWORD = "ShambaPay#2026"

FIRST = [
    "Wanjiru",
    "Kamau",
    "Njeri",
    "Mwangi",
    "Wambui",
    "Otieno",
    "Achieng",
    "Kiprop",
    "Chebet",
    "Mutua",
    "Nduta",
    "Gitau",
    "Muthoni",
    "Kariuki",
    "Wairimu",
    "Njoroge",
]
LAST = [
    "Kimani",
    "Wanjiku",
    "Mugo",
    "Ndungu",
    "Macharia",
    "Ochieng",
    "Odhiambo",
    "Kiptoo",
    "Mutiso",
    "Gachanja",
    "Maina",
    "Irungu",
]
VILLAGES = [
    ("Kiharu", "Mugoiri", "Murang'a"),
    ("Kangema", "Rwathia", "Murang'a"),
    ("Kandara", "Ithiru", "Murang'a"),
    ("Gatanga", "Kihumbu-ini", "Murang'a"),
]


class Command(BaseCommand):
    help = "Create a demo business with users, prices, farmers and deliveries (fake data only)."

    def add_arguments(self, parser):
        parser.add_argument(
            "--wait", type=int, default=180, help="Seconds to wait for the database and migrations (default 180)."
        )

    def handle(self, *args, **opts):
        """Safe to run while the API container is still starting: waits until the database
        is reachable and every migration is applied, retries if Postgres reports a deadlock
        or lost connection, and does nothing if the demo business already exists."""
        deadline = time.monotonic() + opts["wait"]
        self._wait_for_migrations(deadline)
        for attempt in range(1, 6):
            try:
                with transaction.atomic():
                    self._seed()
                return
            except OperationalError as exc:  # deadlock, serialization failure, connection reset
                if attempt == 5:
                    raise
                self.stdout.write(self.style.WARNING(f"Database busy ({exc.__class__.__name__}); retrying in {attempt * 3}s"))
                connections.close_all()
                time.sleep(attempt * 3)

    def _wait_for_migrations(self, deadline):
        announced = False
        while True:
            try:
                conn = connections[DEFAULT_DB_ALIAS]
                conn.ensure_connection()
                executor = MigrationExecutor(conn)
                pending = executor.migration_plan(executor.loader.graph.leaf_nodes())
                if not pending:
                    return
                reason = f"{len(pending)} migrations not applied yet"
            except OperationalError as exc:
                reason = f"database not ready ({exc.__class__.__name__})"
                connections.close_all()
            if time.monotonic() > deadline:
                raise SystemExit(f"Gave up waiting: {reason}. Run `python manage.py migrate` and try again.")
            if not announced:
                self.stdout.write(f"Waiting for the database: {reason}...")
                announced = True
            time.sleep(2)

    def _seed(self):
        if Organization.objects.filter(slug="mavuno-fresh").exists():
            self.stdout.write(self.style.WARNING("Demo data already present; nothing to do."))
            return
        rng = random.Random(42)
        org = Organization.objects.create(
            name="Mavuno Fresh Aggregators (demo)",
            slug="mavuno-fresh",
            min_payout=Decimal("100.00"),
            sms_signature="MavunoFresh",
            payouts_enabled=True,
        )
        kangema = CollectionPoint.objects.create(
            organization=org, name="Kangema Buying Centre", county="Murang'a", location="Kangema town, next to the chief's office"
        )
        kandara = CollectionPoint.objects.create(
            organization=org, name="Kandara Buying Centre", county="Murang'a", location="Kandara market"
        )

        owner = User.objects.create_user(
            "owner@demo.shambapay.test", PASSWORD, name="Grace Owner", role="owner", organization=org, phone="254700000001"
        )
        accountant = User.objects.create_user(
            "accountant@demo.shambapay.test",
            PASSWORD,
            name="Peter Accounts",
            role="accountant",
            organization=org,
            phone="254700000002",
        )
        clerk1 = User.objects.create_user(
            "clerk.kangema@demo.shambapay.test",
            PASSWORD,
            name="Jane Clerk",
            role="clerk",
            organization=org,
            collection_point=kangema,
        )
        clerk2 = User.objects.create_user(
            "clerk.kandara@demo.shambapay.test",
            PASSWORD,
            name="Sam Clerk",
            role="clerk",
            organization=org,
            collection_point=kandara,
        )

        start = timezone.localdate() - timedelta(days=30)
        for crop, variety, grade, price in [
            ("avocado", "hass", "grade_1_export", "70.00"),
            ("avocado", "hass", "grade_2", "45.00"),
            ("avocado", "hass", "oil_reject", "12.00"),
            ("avocado", "fuerte", "grade_1_export", "50.00"),
            ("mango", "apple", "grade_1", "30.00"),
            ("mango", "apple", "grade_2", "18.00"),
        ]:
            PriceListEntry.objects.create(
                organization=org,
                crop=crop,
                variety=variety,
                grade=grade,
                price_per_kg=Decimal(price),
                effective_from=start,
                set_by=owner,
                note="Opening price list",
            )
        PriceListEntry.objects.create(
            organization=org,
            crop="avocado",
            variety="hass",
            grade="grade_1_export",
            price_per_kg=Decimal("72.00"),
            effective_from=timezone.localdate() - timedelta(days=5),
            set_by=owner,
            note="Exporter raised offer",
        )

        farmers = []
        for i in range(16):
            village, ward, county = VILLAGES[i % len(VILLAGES)]
            phone = "254711000000" if i == 15 else f"2547{rng.randint(10, 99)}{rng.randint(100000, 999999)}"
            farmers.append(
                Farmer.objects.create(
                    organization=org,
                    full_name=f"{FIRST[i]} {LAST[i % len(LAST)]}",
                    national_id=str(20000000 + i * 7919),
                    mpesa_phone=phone,
                    collection_point=kangema if i % 2 == 0 else kandara,
                    village=village,
                    ward=ward,
                    county=county,
                    farm_size_acres=Decimal(rng.choice(["0.50", "1.00", "1.50", "2.00", "3.00"])),
                    crops=["avocado"] if i % 3 else ["avocado", "mango"],
                    group_name=rng.choice(["Mugoiri Avocado SHG", "Ithiru Farmers Coop", ""]),
                    consent_data=True,
                    consent_sms=True,
                    consent_at=timezone.now(),
                    created_by=clerk1 if i % 2 == 0 else clerk2,
                )
            )

        now = timezone.now()
        made = 0
        for day in range(12, 0, -1):
            for f in rng.sample(farmers, 6):
                clerk = clerk1 if f.collection_point_id == kangema.id else clerk2
                crop = "mango" if "mango" in f.crops and rng.random() < 0.25 else "avocado"
                grade = (
                    rng.choice(["grade_1_export", "grade_1_export", "grade_2", "oil_reject"])
                    if crop == "avocado"
                    else rng.choice(["grade_1", "grade_2"])
                )
                crates = rng.randint(2, 8)
                gross = Decimal(crates * rng.randint(18, 24)) + Decimal(rng.randint(0, 9)) / 10
                dm = Decimal(rng.randint(205, 280)) / 10 if crop == "avocado" else None
                d = delivery_services.record_delivery(
                    organization=org,
                    user=clerk,
                    data={
                        "client_uuid": uuid.uuid4(),
                        "farmer": f,
                        "crop": crop,
                        "variety": "hass" if crop == "avocado" else "apple",
                        "grade": grade,
                        "crate_count": crates,
                        "gross_kg": gross,
                        "tare_kg": Decimal(crates) * Decimal("1.25"),
                        "dry_matter_pct": dm,
                        "maturity_pass": (dm >= Decimal("21.0")) if dm is not None else None,
                        "delivered_at": now - timedelta(days=day, hours=rng.randint(0, 6)),
                    },
                )
                made += 1
                if day > 2:
                    delivery_services.approve_delivery(delivery=d, user=accountant)

        ledger_services.add_manual_entry(
            organization=org,
            user=accountant,
            farmer=farmers[0],
            entry_type="advance",
            amount=Decimal("1000.00"),
            reason="Cash advance for school fees",
            category="advance",
        )
        ledger_services.add_manual_entry(
            organization=org,
            user=accountant,
            farmer=farmers[1],
            entry_type="deduction",
            amount=Decimal("350.00"),
            reason="Transport, 7 crates to Kandara",
            category="transport",
        )

        other = Organization.objects.create(name="Pwani Mango Traders (demo)", slug="pwani-mango", payouts_enabled=True)
        User.objects.create_user("owner@pwani.shambapay.test", PASSWORD, name="Hassan Owner", role="owner", organization=other)

        self.stdout.write(
            self.style.SUCCESS(
                f"Demo ready: {len(farmers)} farmers, {made} deliveries. Log in with any of these (password {PASSWORD}):\n"
                "  owner@demo.shambapay.test\n  accountant@demo.shambapay.test\n  clerk.kangema@demo.shambapay.test\n"
                "  clerk.kandara@demo.shambapay.test\n  owner@pwani.shambapay.test (second business, for isolation checks)\n"
                "Farmer FM-000016 has phone 254711000000; the mock M-Pesa fails numbers ending 000 so you can try a retry."
            )
        )
