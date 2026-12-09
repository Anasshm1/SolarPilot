"""From checked bill values to the offer options: usage -> sizing -> finance.
The customer space only gets a savings range from here, never a price."""
import math
from datetime import date, timedelta

from solarpilot import reference
from solarpilot.core.finance import compute_offer, energy_cost, kwh_for_amount
from solarpilot.core.sizing import size_options
from solarpilot.core.usage import estimate_year
from solarpilot.errors import ValidationError
from solarpilot.models import BillData, Field, MonthlyUsage, OfferResult, Settings


def build_offers(bill: BillData, settings: Settings,
                 max_panels: int | None = None) -> tuple[MonthlyUsage, list[OfferResult]]:
    """Needs kWh and the bill period. Power (kVA) and the roof (max_panels) limit the system size when known."""
    kwh = bill.electricity_kwh.value
    if not kwh or not bill.period_start.value or not bill.period_end.value:
        raise ValidationError("La consommation (kWh) et la période de la facture sont nécessaires.")
    solar = reference.solar()
    usage = estimate_year(float(kwh), date.fromisoformat(bill.period_start.value),
                          date.fromisoformat(bill.period_end.value),
                          solar["monthly_consumption_factor"])
    max_kwp = bill.power_kva.value if reference.prosol()["max_kwp_equals_subscribed_kva"] else None
    options = size_options(sum(usage.kwh), reference.yield_for_region(settings.region),
                           settings.panel_watt, max_kwp=max_kwp or None, max_panels=max_panels)
    offers = [compute_offer(o, usage, settings, reference.tariffs(), reference.prosol(),
                            solar["monthly_production_share"]) for o in options]
    return usage, offers


TYPICAL_KVA = 4         # subscribed power assumed when the bill is not read (as on bill_01)


def bill_from_amount(amount_dt: float, months: int, today: date | None = None,
                     before_taxes: bool = False) -> BillData:
    """A bill rebuilt from one amount (the amount the customer types next to the bill photo).
    before_taxes=True: the amount is the "TOTAL ÉLECTRICITÉ" line, so gas and taxes are left out."""
    if amount_dt <= 0 or months <= 0:
        raise ValidationError("Entrez le montant et le nombre de mois de la facture.")
    end = today or date.today()
    kwh = kwh_for_amount(amount_dt / months, reference.tariffs(), TYPICAL_KVA if before_taxes else 0,
                         before_taxes) * months
    return BillData(is_steg_bill=True, complete=True, electricity_kwh=Field(kwh), months=Field(months),
                    amount_to_pay_dt=Field(None if before_taxes else amount_dt),
                    period_end=Field(end.isoformat()),
                    period_start=Field((end - timedelta(days=round(months * 30.4))).isoformat()))


def monthly_bill(kwh_by_month: list[float]) -> float:
    """Average electricity bill per month (DT) for a year of consumption."""
    return sum(energy_cost(kwh, reference.tariffs()) for kwh in kwh_by_month) / 12


def savings_range(bill: BillData, settings: Settings) -> tuple[int, int, float]:
    """(low, high, yearly kWh): monthly savings of the smallest and of the biggest system,
    rounded to 5 DT. The customer space shows only this range: no price, no system size."""
    usage, offers = build_offers(bill, settings)
    values = [o.monthly_savings_dt for o in offers]
    low, high = min(values), max(values)
    if high - low < 0.2 * high:                 # one size only: still a range, not a promise
        low = 0.8 * high
    high = min(high, monthly_bill(usage.kwh))   # never more than the bill itself
    low = 5 * math.floor(low / 5)
    return low, max(low + 5, 5 * round(high / 5)), sum(usage.kwh)
