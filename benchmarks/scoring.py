"""Compare a model's answer with the true values of a bill, field by field."""
from __future__ import annotations

import re
import unicodedata
from datetime import datetime
from difflib import SequenceMatcher

FLAG_FIELDS = {"is_steg_bill", "complete"}
DATE_FIELDS = {"period_start", "period_end"}
NUMBER_FIELDS = {"months", "electricity_kwh", "power_kva", "amount_to_pay_dt"}
TEXT_FIELDS = {"customer_name", "address"}
TEXT_SIMILARITY = 0.85        # names and addresses: at least 85% similar after normalisation
NUMBER_TOLERANCE = 0.01

_DATE_FORMATS = ("%Y-%m-%d", "%Y.%m.%d", "%Y/%m/%d", "%d/%m/%Y", "%d.%m.%Y", "%d-%m-%Y")


def to_number(value) -> float | None:
    """Read a number, including Tunisian formats: "7 316,000" -> 7316.0, "92.000" -> 92.0."""
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    text = re.sub(r"[^\d,.\-]", "", str(value))      # drops spaces and units (DT, kWh)
    if "," in text:                                    # comma = decimal separator
        text = text.replace(".", "").replace(",", ".")
    try:
        return float(text)
    except ValueError:
        return None


def to_date(value) -> str | None:
    """Return the date as YYYY-MM-DD, or None."""
    text = str(value or "").strip()
    for fmt in _DATE_FORMATS:
        try:
            return datetime.strptime(text, fmt).date().isoformat()
        except ValueError:
            continue
    return None


def to_bool(value) -> bool | None:
    if isinstance(value, bool):
        return value
    if isinstance(value, str) and value.strip().lower() in ("true", "false"):
        return value.strip().lower() == "true"
    return None


def normalize_text(value) -> str:
    """Upper case, no accents, no punctuation, single spaces."""
    text = unicodedata.normalize("NFKD", str(value or "")).encode("ascii", "ignore").decode()
    return " ".join(re.sub(r"[^A-Z0-9]+", " ", text.upper()).split())


def is_empty(value) -> bool:
    return value is None or (isinstance(value, str) and not value.strip()) or value == []


def field_correct(field: str, expected, got) -> bool:
    if expected is None:                      # not on the bill: the answer must be empty
        return is_empty(got)
    if field in FLAG_FIELDS:
        return to_bool(got) == expected
    if field == "steg_ref":
        digits = re.sub(r"\D", "", str(got or ""))
        return digits != "" and digits == re.sub(r"\D", "", str(expected))
    if field in DATE_FIELDS:
        return to_date(got) == expected
    if field in NUMBER_FIELDS:
        number = to_number(got)
        return number is not None and abs(number - float(expected)) <= NUMBER_TOLERANCE
    if field in TEXT_FIELDS:
        a, b = normalize_text(got), normalize_text(expected)
        return bool(a) and SequenceMatcher(None, a, b).ratio() >= TEXT_SIMILARITY
    return got == expected


def score(expected: dict, answer: dict | None) -> dict[str, bool]:
    """True/False for every scored field. A missing answer scores False everywhere."""
    if answer is None:
        return {field: False for field in expected}
    return {field: field_correct(field, value, answer.get(field)) for field, value in expected.items()}
