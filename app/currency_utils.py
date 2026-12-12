from decimal import Decimal, InvalidOperation


def to_paise(value) -> int:
    """Parse a positive finite rupee amount into integer paise."""
    if isinstance(value, bool) or value is None:
        raise ValueError("amount")
    text = str(value).strip()
    if not text:
        raise ValueError("amount")
    try:
        dec = Decimal(text)
    except InvalidOperation as exc:
        raise ValueError("amount") from exc
    if not dec.is_finite() or dec <= 0:
        raise ValueError("amount")
    if dec.as_tuple().exponent < -2:
        raise ValueError("amount")
    return int((dec * 100).to_integral_exact())


def format_paise(paise: int) -> str:
    """Format integer paise as a two-decimal rupee string."""
    return f"{paise // 100}.{paise % 100:02d}"


def to_float(value):
    return to_paise(value) / 100.0


def round_rupees(value):
    return round(to_float(value), 2)


def as_money(value):
    if isinstance(value, int) and not isinstance(value, bool):
        return f"{value:.2f}"
    return format_paise(to_paise(value))
