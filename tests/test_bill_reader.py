"""read_bill and check_bill with a fake LLM client (no API call)."""
import pytest

from solarpilot.ai.bill_reader import check_bill, read_bill, to_number
from solarpilot.errors import UnreadableImageError
from solarpilot.models import BillData


class FakeClient:
    def __init__(self, answer: dict):
        self.answer = answer

    def complete_json(self, prompt, images, json_schema=None, cache=False):
        return self.answer


def answer(**changes) -> dict:
    # A bill as a correct model would read it.
    data = {"is_steg_bill": True, "complete": True, "steg_ref": "123456789",
            "customer_name": "X", "address": "Y", "period_start": "2022-08-09",
            "period_end": "2022-10-06", "months": 2, "electricity_kwh": 400,
            "power_kva": 4, "amount_to_pay_dt": 92.0, "uncertain_fields": []}
    data.update(changes)
    return data


def uncertain(bill: BillData) -> set[str]:
    return {name for name in ("steg_ref", "period_start", "period_end", "months",
                              "electricity_kwh", "power_kva", "amount_to_pay_dt")
            if getattr(bill, name).uncertain}


@pytest.mark.parametrize("text, number", [("7 316,000", 7316.0), ("92,000", 92.0),
                                          ("171.872", 171.872), (400, 400), ("abc", None)])
def test_to_number(text, number):
    assert to_number(text) == number


def test_good_bill_has_no_flags():
    bill = read_bill(b"img", FakeClient(answer()))
    assert bill.complete
    assert bill.electricity_kwh.value == 400
    assert uncertain(bill) == set()


def test_not_a_bill():
    with pytest.raises(UnreadableImageError):
        read_bill(b"img", FakeClient(answer(is_steg_bill=False)))


def test_missing_kwh_is_incomplete():
    bill = read_bill(b"img", FakeClient(answer(electricity_kwh=None)))
    assert not bill.complete


def test_months_computed_from_dates():
    bill = read_bill(b"img", FakeClient(answer(months=None)))
    assert bill.months.value == 2


def test_amount_as_tunisian_string():
    bill = read_bill(b"img", FakeClient(answer(amount_to_pay_dt="92,000")))
    assert bill.amount_to_pay_dt.value == 92.0
    assert not bill.amount_to_pay_dt.uncertain


def test_one_tranche_only_is_flagged():
    # Real mistake seen in the benchmark: only one tranche of kWh read -> amount does not match.
    bill = read_bill(b"img", FakeClient(answer(electricity_kwh=40)))
    assert {"electricity_kwh", "amount_to_pay_dt"} <= uncertain(bill)


def test_reversed_dates_flagged():
    bill = read_bill(b"img", FakeClient(answer(period_start="2022-10-06", period_end="2022-08-09")))
    assert {"period_start", "period_end"} <= uncertain(bill)


def test_model_flags_are_kept():
    bill = read_bill(b"img", FakeClient(answer(uncertain_fields=["steg_ref"])))
    assert "steg_ref" in uncertain(bill)


def test_check_bill_on_empty_bill():
    assert uncertain(check_bill(BillData.empty())) == set()
