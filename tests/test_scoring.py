"""Scoring of the bill reader's answers against the true values."""
from benchmarks.scoring import field_correct, score, to_date, to_number


def test_tunisian_numbers():
    assert to_number("7 316,000") == 7316.0
    assert to_number("171 872,000 DT") == 171872.0
    assert to_number("92.000") == 92.0
    assert to_number("1.312,400") == 1312.4
    assert to_number(400) == 400.0
    assert to_number("") is None
    assert to_number(True) is None


def test_dates_in_bill_formats():
    assert to_date("2019.12.04") == "2019-12-04"
    assert to_date("09/12/2015") == "2015-12-09"
    assert to_date("2022-10-06") == "2022-10-06"
    assert to_date("not a date") is None


def test_text_fields_allow_small_differences():
    assert field_correct("customer_name", "MR KAMEL HADDAD", "Mr Kamel Haddad")
    assert field_correct("address", "AV HABIB BOURGUIBA, 4011 H SOUSSE", "AV. HABIB BOURGUIBA 4011 H.SOUSSE")
    assert not field_correct("customer_name", "MR KAMEL HADDAD", "MR ALI BEN SALAH")


def test_reference_compares_digits_only():
    assert field_correct("steg_ref", "123456789", "12345 678 9")
    assert not field_correct("steg_ref", "123456789", None)


def test_null_means_the_value_must_be_empty():
    assert field_correct("power_kva", None, None)
    assert not field_correct("power_kva", None, 6)


def test_score_without_answer_is_all_false():
    assert score({"months": 2, "electricity_kwh": 400}, None) == {"months": False, "electricity_kwh": False}


def test_gas_value_is_not_accepted_as_electricity():
    assert not field_correct("electricity_kwh", 3810, 13000)
