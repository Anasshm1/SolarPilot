"""Read a STEG bill from a photo.

The prompt (prompts/bill_reader.txt) and the JSON schema below are shared by the app and by
benchmarks/llm_study.py, so the benchmark measures exactly what the app does.
"""
import re
from datetime import date

from solarpilot import reference
from solarpilot.core.finance import steg_bill_amount
from solarpilot.errors import UnreadableImageError
from solarpilot.llm.client import LLMClient, get_client
from solarpilot.llm.prompts import load_prompt
from solarpilot.models import BILL_FIELDS, BillData


def _nullable(json_type: str, **extra) -> dict:
    return {"anyOf": [{"type": json_type, **extra}, {"type": "null"}]}


BILL_SCHEMA = {
    "type": "object",
    "properties": {
        "is_steg_bill": {"type": "boolean"},
        "complete": {"type": "boolean"},
        "estimated_reading": {"type": "boolean"},
        "steg_ref": _nullable("string"),
        "customer_name": _nullable("string"),
        "address": _nullable("string"),
        "period_start": _nullable("string", format="date"),
        "period_end": _nullable("string", format="date"),
        "months": _nullable("integer"),
        "electricity_kwh": _nullable("number"),
        "power_kva": _nullable("number"),
        "amount_to_pay_dt": _nullable("number"),
        "uncertain_fields": {"type": "array", "items": {"type": "string", "enum": BILL_FIELDS}},
    },
    "required": ["is_steg_bill", "complete", "estimated_reading", *BILL_FIELDS, "uncertain_fields"],
    "additionalProperties": False,
}


def bill_prompt() -> str:
    return load_prompt("bill_reader")


NUMBER_FIELDS = ("months", "electricity_kwh", "power_kva", "amount_to_pay_dt")
DATE_FIELDS = ("period_start", "period_end")
MAX_KWH_PER_MONTH = 3000          # above this, a home bill is suspicious


def to_number(value) -> float | None:
    """Read a number written the Tunisian way: "7 316,000" -> 7316.0, "171.872" stays 171.872."""
    if value is None or isinstance(value, (int, float)):
        return value
    text = re.sub(r"[^\d,.\-]", "", str(value))
    if not text:
        return None
    if "," in text:                       # comma = decimal separator, dots/spaces = thousands
        text = text.replace(".", "").replace(",", ".")
    try:
        return float(text)
    except ValueError:
        return None


def to_date(value) -> date | None:
    if not value:
        return None
    try:
        return date.fromisoformat(str(value)[:10])
    except ValueError:
        return None


def _months_between(start: date, end: date) -> int:
    return max(1, round((end - start).days / 30.4))


def check_bill(bill: BillData, tariffs: dict | None = None) -> BillData:
    """Clean the values and flag the ones that look wrong, so the installer checks them.
    Values are never changed silently: only types are fixed and missing months are computed."""
    tariffs = tariffs or reference.tariffs()
    for name in NUMBER_FIELDS:
        f = getattr(bill, name)
        if f.value is not None:
            number = to_number(f.value)
            if number is None:
                f.uncertain = True
            f.value = number
    for name in DATE_FIELDS:
        f = getattr(bill, name)
        if f.value is not None:
            d = to_date(f.value)
            f.uncertain = f.uncertain or d is None
            f.value = d.isoformat() if d else None

    start, end = to_date(bill.period_start.value), to_date(bill.period_end.value)
    if start and end:
        if end <= start:
            bill.period_start.uncertain = bill.period_end.uncertain = True
        elif bill.months.value is None:
            bill.months.value = _months_between(start, end)
    if bill.months.value is not None:
        bill.months.value = int(bill.months.value)
        if not 1 <= bill.months.value <= 24:
            bill.months.uncertain = True

    kwh, months = bill.electricity_kwh.value, bill.months.value
    if kwh is not None:
        if kwh <= 0 or (months and kwh / months > MAX_KWH_PER_MONTH):
            bill.electricity_kwh.uncertain = True

    # The amount should be close to what the STEG tariff gives for these kWh.
    # A large gap often means a misread (one tranche only, decimal point) or arrears on the bill.
    amount = bill.amount_to_pay_dt.value
    if kwh and months and amount:
        expected = months * steg_bill_amount(kwh / months, tariffs, bill.power_kva.value or 0)
        if not 0.5 <= amount / expected <= 2.0:
            bill.electricity_kwh.uncertain = True
            bill.amount_to_pay_dt.uncertain = True
    return bill


def read_bill(image: bytes, client: LLMClient | None = None) -> BillData:
    """Photo of a STEG bill -> checked values, uncertain ones flagged.
    Raises UnreadableImageError if the photo is not a STEG bill, LLMError if the API fails.
    An incomplete bill is returned with complete=False: the installer fills in what is missing."""
    client = client or get_client()
    data = client.complete_json(bill_prompt(), [image], BILL_SCHEMA, cache=True)
    bill = BillData.from_json(data)
    if not bill.is_steg_bill:
        raise UnreadableImageError("This photo does not look like a STEG bill.")
    bill = check_bill(bill)
    required = (bill.steg_ref, bill.period_start, bill.period_end, bill.electricity_kwh,
                bill.amount_to_pay_dt)
    bill.complete = bill.complete and all(f.value is not None for f in required)
    return bill
