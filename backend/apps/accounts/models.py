from decimal import Decimal

from django.conf import settings
from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.db import models, transaction


class Organization(models.Model):
    """One business (aggregator). Every other table hangs off an organization so
    several businesses can share one deployment without seeing each other's data."""

    name = models.CharField(max_length=200)
    slug = models.SlugField(max_length=60, unique=True)
    min_payout = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("100.00"),
        help_text="Balances below this carry forward to the next pay run.",
    )
    sms_signature = models.CharField(max_length=30, default="ShambaPay")
    payouts_enabled = models.BooleanField(
        default=False,
        help_text="Real M-Pesa pay runs are allowed. Businesses that sign up themselves start with this off "
        "until the platform operator has checked them.",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "organizations"

    def __str__(self):
        return self.name

    @property
    def payouts_locked(self):
        """True while this business may not send real M-Pesa payouts. The mock provider
        moves no money, so nothing is locked on a demo deployment."""
        return not self.payouts_enabled and settings.MPESA["PROVIDER"] != "mock"


class OrgScopedModel(models.Model):
    organization = models.ForeignKey(Organization, on_delete=models.PROTECT, related_name="+")

    class Meta:
        abstract = True


class CollectionPoint(OrgScopedModel):
    name = models.CharField(max_length=120)
    county = models.CharField(max_length=60)
    location = models.CharField(max_length=200, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "collection_points"
        constraints = [models.UniqueConstraint(fields=["organization", "name"], name="uniq_collection_point_name")]
        ordering = ["name"]

    def __str__(self):
        return self.name


class UserManager(BaseUserManager):
    use_in_migrations = True

    def _create_user(self, email, password, **extra):
        if not email:
            raise ValueError("Email is required")
        user = self.model(email=self.normalize_email(email).lower(), **extra)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_user(self, email, password=None, **extra):
        extra.setdefault("is_staff", False)
        extra.setdefault("is_superuser", False)
        return self._create_user(email, password, **extra)

    def create_superuser(self, email, password=None, **extra):
        extra.setdefault("is_staff", True)
        extra.setdefault("is_superuser", True)
        extra.setdefault("role", User.Role.OWNER)
        return self._create_user(email, password, **extra)


class User(AbstractUser):
    class Role(models.TextChoices):
        OWNER = "owner", "Owner"
        CLERK = "clerk", "Clerk"
        ACCOUNTANT = "accountant", "Accountant"

    username = None
    first_name = None
    last_name = None
    name = models.CharField(max_length=150)
    email = models.EmailField(unique=True)
    phone = models.CharField(max_length=12, blank=True)
    role = models.CharField(max_length=20, choices=Role.choices)
    organization = models.ForeignKey(Organization, on_delete=models.PROTECT, null=True, blank=True, related_name="users")
    collection_point = models.ForeignKey(CollectionPoint, on_delete=models.PROTECT, null=True, blank=True, related_name="clerks")

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["name"]

    objects = UserManager()

    class Meta:
        db_table = "users"

    def __str__(self):
        return f"{self.name} ({self.role})"


class Sequence(models.Model):
    """Gap-free counters for farmer codes, receipt numbers and lot codes.
    Row-locked so two clerks can never get the same number."""

    organization = models.ForeignKey(Organization, on_delete=models.CASCADE)
    key = models.CharField(max_length=60)
    value = models.PositiveBigIntegerField(default=0)

    class Meta:
        db_table = "sequences"
        constraints = [models.UniqueConstraint(fields=["organization", "key"], name="uniq_sequence_key")]

    @classmethod
    def next_value(cls, organization, key):
        with transaction.atomic():
            seq, _ = cls.objects.get_or_create(organization=organization, key=key)
            seq = cls.objects.select_for_update().get(pk=seq.pk)
            seq.value += 1
            seq.save(update_fields=["value"])
            return seq.value


class AppendOnlyModel(models.Model):
    """Rows that may be inserted but never updated or deleted (ledger, audit, adjustments).
    A database trigger enforces the same rule on PostgreSQL."""

    class Meta:
        abstract = True

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise PermissionError(f"{type(self).__name__} rows are append-only")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise PermissionError(f"{type(self).__name__} rows are append-only")


class AuditLog(AppendOnlyModel):
    organization = models.ForeignKey(Organization, on_delete=models.PROTECT, null=True, related_name="+")
    user = models.ForeignKey(User, on_delete=models.PROTECT, null=True, related_name="+")
    action = models.CharField(max_length=40)
    entity = models.CharField(max_length=60)
    entity_id = models.CharField(max_length=40)
    before = models.JSONField(null=True, blank=True)
    after = models.JSONField(null=True, blank=True)
    ip = models.GenericIPAddressField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "audit_logs"
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["organization", "entity", "entity_id"]),
            models.Index(fields=["created_at"]),
        ]
