from decimal import ROUND_HALF_UP, Decimal


def round_half_up(value: float | Decimal, places: int = 0) -> Decimal:
    """Round half up on the decimal representation (8.25 -> 8.3, 12.5 -> 13)."""
    d = value if isinstance(value, Decimal) else Decimal(str(value))
    quantum = Decimal(1).scaleb(-places)
    return d.quantize(quantum, rounding=ROUND_HALF_UP)


def percent(numerator: int, denominator: int) -> int:
    """Whole percent, rounded half up, computed exactly with Decimal."""
    return int(round_half_up(Decimal(numerator) * 100 / Decimal(denominator)))
