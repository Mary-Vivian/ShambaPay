from decimal import ROUND_HALF_UP, Decimal

CENT = Decimal("0.01")


def q2(value):
    """Round to 2 dp using commercial rounding (half up), never banker's rounding."""
    return Decimal(value).quantize(CENT, rounding=ROUND_HALF_UP)


def kes(value):
    return f"KES {q2(value):,.2f}"
