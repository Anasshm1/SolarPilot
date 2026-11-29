"""Sizing, usage and finance, checked against calculations done by hand."""
from datetime import date

import pytest

from solarpilot import reference
from solarpilot.core.finance import (compute_offer, electricity_total, energy_cost, energy_price,
                                     kwh_for_amount, steg_bill_amount, subsidy, yearly_savings)
from solarpilot.core.offer import bill_from_amount, savings_range
from solarpilot.core.sizing import size_options
from solarpilot.core.usage import estimate_year
from solarpilot.errors import ValidationError
from solarpilot.models import MonthlyUsage, Settings, SystemOption

T = reference.tariffs()
P = reference.prosol()
FLAT = [1.0] * 12
EVEN = [1 / 12] * 12


# ---------- tariffs ----------

@pytest.mark.parametrize("kwh, price", [(40, 0.062), (100, 0.096), (200, 0.176),
                                        (201, 0.218), (500, 0.341), (800, 0.414)])
def test_energy_price_brackets(kwh, price):
    assert energy_price(kwh, T) == price


def test_steg_bill_amount_bill_01():
    # bill_01: 400 kWh over 2 months -> 200 kWh/month, 4 kVA.
    # energy 200 x 0.176 = 35.200 ; with 13% VAT = 39.776 ; CL + FTE 200 x 0.006 = 1.200
    # fixed fee 4 x 0.700 = 2.800 ; with 19% VAT = 3.332 ; total 44.308 DT per month
    assert steg_bill_amount(200, T, power_kva=4) == pytest.approx(44.308)
    # Two months = 88.616 DT; the real bill says 92.000 (radio tax and rounding not modelled).
    assert 2 * steg_bill_amount(200, T, power_kva=4) == pytest.approx(92.0, rel=0.05)


def test_energy_cost_zero():
    assert energy_cost(0, T) == 0.0


# ---------- usage ----------

def test_full_year_keeps_total():
    usage = estimate_year(3000, date(2025, 1, 1), date(2025, 12, 31), FLAT)
    assert sum(usage.kwh) == pytest.approx(3000, abs=1)


def test_two_months_flat():
    # January + February = 2/12 of the year -> 500 kWh x 6 = 3000 kWh/year, 250 per month.
    usage = estimate_year(500, date(2025, 1, 1), date(2025, 2, 28), FLAT)
    assert usage.kwh == [250.0] * 12


def test_summer_bill_is_not_doubled_naively():
    # A July-August bill is high because of air conditioning: the yearly estimate must be
    # lower than "bill x 6".
    factors = reference.solar()["monthly_consumption_factor"]
    usage = estimate_year(800, date(2025, 7, 1), date(2025, 8, 31), factors)
    assert sum(usage.kwh) < 800 * 6
    assert usage.kwh[7] > usage.kwh[3]          # August above April


def test_real_bill_02_period():
    factors = reference.solar()["monthly_consumption_factor"]
    usage = estimate_year(1560, date(2019, 12, 4), date(2020, 7, 27), factors)
    assert 2000 < sum(usage.kwh) < 3000


@pytest.mark.parametrize("kwh, start, end", [(0, date(2025, 1, 1), date(2025, 2, 1)),
                                             (100, date(2025, 3, 1), date(2025, 2, 1))])
def test_usage_rejects_bad_input(kwh, start, end):
    with pytest.raises(ValidationError):
        estimate_year(kwh, start, end, FLAT)


# ---------- sizing ----------

def test_size_options_by_hand():
    # 3000 kWh/year, 1600 kWh/kWp, 550 W panels:
    #  50%: 1500/1600 = 0.94 kWp -> 1.70 panels -> 2 panels = 1.10 kWp -> 1760 kWh
    #  80%: 2400/1600 = 1.50 kWp -> 2.73 panels -> 3 panels = 1.65 kWp -> 2640 kWh
    # 100%: 3000/1600 = 1.88 kWp -> 3.41 panels -> 4 panels = 2.20 kWp -> 3520 kWh
    options = size_options(3000, 1600, 550)
    assert [(o.panels, o.kwp, o.production_kwh) for o in options] == [
        (2, 1.1, 1760), (3, 1.65, 2640), (4, 2.2, 3520)]


def test_size_options_limited_by_subscribed_power():
    # 2 kVA -> at most floor(2000 / 550) = 3 panels; the 100% option repeats 3 panels and is dropped.
    options = size_options(3000, 1600, 550, max_kwp=2)
    assert [o.panels for o in options] == [2, 3]


def test_size_options_limited_by_roof():
    assert [o.panels for o in size_options(3000, 1600, 550, max_panels=2)] == [2]


def test_size_options_rejects_zero():
    with pytest.raises(ValidationError):
        size_options(0, 1600, 550)


# ---------- subsidy ----------

def test_subsidy_economique_kit():
    # 1200-1800 kWh/year: 1500 DT, only for a kit of the household's size (STEG, 01/10/2025).
    assert subsidy(3000, 1500, 1.0, P) == 1500     # category 1: more than 570 Wc, up to 1000 Wc
    assert subsidy(3000, 1500, 1.1, P) == 0        # too big for category 1
    assert subsidy(3000, 1500, 0.55, P) == 0       # too small for a kit
    assert subsidy(3500, 1700, 1.1, P) == 1500     # category 2: more than 1000 Wc, up to 1299 Wc
    assert subsidy(3500, 1700, 1.0, P) == 0


def test_subsidy_capped():
    assert subsidy(7040, 3000, 2.2, P) == 1500     # 30% = 2112 -> capped at 1500


def test_subsidy_rate():
    assert subsidy(1000, 3000, 0.3, P) == pytest.approx(300)   # 30% of 1000


def test_no_subsidy_for_small_consumers():
    assert subsidy(3000, 1000, 1.0, P) == 0        # under 1200 kWh: PROSOL Elec Social, not an offer


def test_every_prosol_rule_has_a_source():
    from solarpilot.core.documents import CHECKS
    rules = [*P["programs"], P["social_program"], P["loan"], P["max_kwp"], P["net_metering"],
             P["fees_and_delays"], P["batteries"]]
    checks = [check for rule in rules for check in rule["checks"]] + CHECKS
    assert all(rule["checks"] for rule in rules)
    for check in checks:
        assert check["status"] in ("vérifié", "à confirmer"), check
        assert check["rule"] and check["source"] and check["checked_on"] == "2026-11-26", check
        assert check["status"] == "à confirmer" or check["url"].startswith("https://"), check


# ---------- savings and offer ----------

def test_savings_full_cover():
    # 100 kWh every month, production covers it all.
    # cost of 100 kWh = 100 x 0.096 x 1.13 + 100 x 0.006 = 11.448 DT -> 137.376 DT/year
    usage = MonthlyUsage(kwh=[100.0] * 12)
    assert yearly_savings(usage, 1200, EVEN, T) == pytest.approx(137.376)


def test_savings_no_production():
    usage = MonthlyUsage(kwh=[100.0] * 12)
    assert yearly_savings(usage, 0, EVEN, T) == 0


def test_surplus_is_carried_over():
    # All the production in the first 6 months: the surplus pays the last 6 months.
    usage = MonthlyUsage(kwh=[100.0] * 12)
    share = [1 / 6] * 6 + [0.0] * 6
    assert yearly_savings(usage, 1200, share, T) == pytest.approx(137.376)


def test_partial_cover_drops_bracket():
    # 250 kWh/month (0.218) -> 150 kWh billed (0.176).
    # 250: 250 x 0.218 x 1.13 + 1.5 = 63.085 ; 150: 150 x 0.176 x 1.13 + 0.9 = 30.732
    usage = MonthlyUsage(kwh=[250.0] * 12)
    assert yearly_savings(usage, 1200, EVEN, T) == pytest.approx(12 * (63.085 - 30.732))


def test_compute_offer():
    settings = Settings("Test", "", None, "Sousse", 550, 3200, 0.0)
    option = SystemOption(coverage=1.0, kwp=2.2, panels=4, production_kwh=3520)
    usage = MonthlyUsage(kwh=[250.0] * 12)
    offer = compute_offer(option, usage, settings, T, P, EVEN)
    assert offer.price_dt == pytest.approx(7040)     # 2.2 x 3200
    assert offer.subsidy_dt == pytest.approx(1500)
    assert offer.net_price_dt == pytest.approx(5540)
    yearly = offer.monthly_savings_dt * 12
    assert offer.payback_years == pytest.approx(5540 / yearly, abs=0.1)


def test_region_yield():
    assert reference.yield_for_region("Tunis") == 1500
    assert reference.yield_for_region("Gabès") == 1700
    assert reference.yield_for_region("Unknown") == 1600


# ---------- website estimate ----------

def test_bill_amount_gives_the_consumption():
    bill = bill_from_amount(92, 2, today=date(2022, 10, 6))
    assert bill.electricity_kwh.value == pytest.approx(400, abs=2)       # bill_01: 400 kWh for 92 DT


def test_savings_range_stays_within_the_bill():
    settings = Settings("Test", "", None, "Sousse", 550, 3200, 0.0)
    low, high, yearly = savings_range(bill_from_amount(30, 2, today=date(2026, 11, 28)), settings)  # about 19 DT of bill per month
    assert low < high <= 20 and low % 5 == 0 and high % 5 == 0
    low, high, _ = savings_range(bill_from_amount(92, 2, today=date(2026, 11, 28)), settings)
    assert (low, high) == (40, 50)


def test_electricity_total_line_gives_the_consumption():
    # bill_04 (2026): TOTAL ÉLECTRICITÉ 53.800 DT for 250 kWh over 2 months, 7 kVA; the gas is apart.
    tariffs = reference.tariffs()
    assert electricity_total(125, tariffs, 7) == pytest.approx(53.8 / 2)
    assert kwh_for_amount(53.8 / 2, tariffs, 7, before_taxes=True) == pytest.approx(125, abs=0.5)
    bill = bill_from_amount(53.8, 2, before_taxes=True)          # power not known: 4 kVA assumed
    assert 250 < bill.electricity_kwh.value < 280 and bill.amount_to_pay_dt.value is None
