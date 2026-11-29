"""Text formats shared by the screens, the PDF and the WhatsApp messages (French, Tunisia)."""
from datetime import datetime


def format_dt(amount: float) -> str:
    """Exact amount, 3 decimals for millimes: 1 312,400 DT."""
    text = f"{amount:,.3f}".replace(",", " ").replace(".", ",")
    return f"{text} DT"


def format_dt_round(amount: float) -> str:
    """Whole dinars, for big numbers on screen: 3 780 DT."""
    return f"{amount:,.0f} DT".replace(",", " ")


def days_since(moment: datetime | None, now: datetime | None = None) -> int:
    if moment is None:
        return 0
    return max(0, ((now or datetime.now()) - moment).days)


def first_name(name: str) -> str:
    """'MR SALEM BEN ALI' -> 'Salem'; used to greet customers."""
    words = [w for w in name.split() if w.upper().strip(".") not in {"MR", "MME", "MLLE", "M"}]
    return words[0].capitalize() if words else name


def clean_phone(phone: str) -> str:
    """8 digits of a Tunisian number ('22 123 456', '+216 22 123 456' -> '22123456'), '' if invalid."""
    digits = "".join(ch for ch in phone if ch.isdigit())
    for prefix in ("00216", "216"):
        if len(digits) == 8 + len(prefix) and digits.startswith(prefix):
            digits = digits[len(prefix):]
    return digits if len(digits) == 8 else ""
