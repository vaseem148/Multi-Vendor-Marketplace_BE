"""Money formatting shared by the dashboard stat endpoints."""
from decimal import ROUND_HALF_UP, Decimal

TWO_PLACES = Decimal("0.01")


def money(value):
    """Return an aggregate as a plain 2-decimal string.

    Sum() over a DecimalField hands back values like Decimal("414347.760000000");
    str()-ing those straight into JSON leaks the database scale into the UI.
    """
    return str(Decimal(value or 0).quantize(TWO_PLACES, rounding=ROUND_HALF_UP))
