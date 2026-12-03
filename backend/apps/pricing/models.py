from django.conf import settings
from django.db import models

from apps.accounts.models import AppendOnlyModel, OrgScopedModel


class PriceListEntry(OrgScopedModel, AppendOnlyModel):
    """A price per kg for one crop/variety/grade from a date. A change is a new row,
    so a past delivery always keeps the price it was recorded at."""

    crop = models.SlugField(max_length=40)
    variety = models.SlugField(max_length=40, blank=True, default="")
    grade = models.SlugField(max_length=40)
    price_per_kg = models.DecimalField(max_digits=12, decimal_places=2)
    effective_from = models.DateField()
    set_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    note = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "price_list"
        ordering = ["crop", "variety", "grade", "-effective_from", "-created_at"]
        indexes = [models.Index(fields=["organization", "crop", "variety", "grade", "effective_from"])]
        constraints = [models.CheckConstraint(condition=models.Q(price_per_kg__gt=0), name="price_positive")]

    def __str__(self):
        return f"{self.crop}/{self.variety}/{self.grade} @ {self.price_per_kg} from {self.effective_from}"


def price_for(organization, crop, variety, grade, on_date):
    """The latest price row in force on `on_date`, or None."""
    return (
        PriceListEntry.objects.filter(
            organization=organization, crop=crop, variety=variety or "", grade=grade, effective_from__lte=on_date
        )
        .order_by("-effective_from", "-created_at")
        .first()
    )


def current_prices(organization, on_date):
    rows = (
        PriceListEntry.objects.filter(organization=organization, effective_from__lte=on_date)
        .order_by("crop", "variety", "grade", "-effective_from", "-created_at")
        .select_related("set_by")
    )
    seen, current = set(), []
    for row in rows:
        key = (row.crop, row.variety, row.grade)
        if key not in seen:
            seen.add(key)
            current.append(row)
    return current
