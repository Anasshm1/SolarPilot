"""STEG bill amounts, PROSOL subsidy, savings and payback."""
from solarpilot.errors import ValidationError
from solarpilot.models import MonthlyUsage, OfferResult, Settings, SystemOption


def energy_price(monthly_kwh: float, tariffs: dict) -> float:
    """Price per kWh of the bracket reached; STEG applies it to all the kWh of the month."""
    for bracket in tariffs["energy_brackets"]:
        limit = bracket["up_to_kwh_per_month"]
        if limit is None or monthly_kwh <= limit:
            return bracket["price_dt_per_kwh"]
    raise ValidationError("No tariff bracket found.")


def energy_cost(monthly_kwh: float, tariffs: dict) -> float:
    """Part of a monthly bill that depends on consumption: energy, CL, FTE and their VAT."""
    if monthly_kwh <= 0:
        return 0.0
    taxes = tariffs["taxes"]
    energy = monthly_kwh * energy_price(monthly_kwh, tariffs)
    return energy * (1 + taxes["vat_rate_energy"]) + monthly_kwh * (taxes["cl_dt_per_kwh"] + taxes["fte_dt_per_kwh"])


def steg_bill_amount(monthly_kwh: float, tariffs: dict, power_kva: float = 0) -> float:
    """Amount in DT of one month of STEG electricity bill (without the RTT radio tax)."""
    fixed = power_kva * tariffs["fixed_fee_dt_per_kva_per_month"]
    return round(energy_cost(monthly_kwh, tariffs) + fixed * (1 + tariffs["taxes"]["vat_rate_fixed_fee"]), 3)


def electricity_total(monthly_kwh: float, tariffs: dict, power_kva: float = 0) -> float:
    """The "TOTAL ÉLECTRICITÉ" line of one month: energy and fixed fee, before taxes.
    Checked on bills/bill_04 (2026): 250 kWh over 2 months, 7 kVA -> 53.800 DT."""
    energy = monthly_kwh * energy_price(monthly_kwh, tariffs) if monthly_kwh > 0 else 0.0
    return energy + power_kva * tariffs["fixed_fee_dt_per_kva_per_month"]


def kwh_for_amount(monthly_amount_dt: float, tariffs: dict, power_kva: float = 0,
                   before_taxes: bool = False) -> float:
    """Monthly kWh whose STEG bill is this amount (the bill only grows with the kWh).
    before_taxes=True: the amount is the "TOTAL ÉLECTRICITÉ" line (no gas, no taxes)."""
    amount = electricity_total if before_taxes else steg_bill_amount
    low, high = 0.0, 5000.0
    if amount(high, tariffs, power_kva) <= monthly_amount_dt:
        return high
    for _ in range(40):
        middle = (low + high) / 2
        if amount(middle, tariffs, power_kva) < monthly_amount_dt:
            low = middle
        else:
            high = middle
    return round(high, 1)


def yearly_savings(usage: MonthlyUsage, production_kwh: float, production_share: list[float],
                   tariffs: dict) -> float:
    """Bill savings over one year. Surplus production is carried over to the next months
    (net metering), as STEG does; a surplus left at the end of the year is lost."""
    credit = 0.0
    savings = 0.0
    for month in range(12):
        consumption = usage.kwh[month]
        produced = production_kwh * production_share[month] + credit
        billed = max(consumption - produced, 0.0)
        credit = max(produced - consumption, 0.0)
        savings += energy_cost(consumption, tariffs) - energy_cost(billed, tariffs)
    return savings


def _in_range(yearly_kwh: float, program: dict) -> bool:
    high = program["annual_kwh_max"]
    return yearly_kwh >= program["annual_kwh_min"] and (high is None or yearly_kwh <= high)


def kit_category(yearly_kwh: float, prosol: dict) -> dict | None:
    """Kit size allowed by PROSOL Elec Économique for this consumption, None if not eligible."""
    for program in prosol["programs"]:
        if "kit_categories" in program and _in_range(yearly_kwh, program):
            return next((c for c in program["kit_categories"] if yearly_kwh <= c["annual_kwh_max"]), None)
    return None


def subsidy(price_dt: float, yearly_kwh: float, kwp: float, prosol: dict) -> float:
    """PROSOL subsidy for this household and system (first program whose conditions match).
    PROSOL Elec Économique pays only for a kit of the size of the household's category."""
    for program in prosol["programs"]:
        if not _in_range(yearly_kwh, program):
            continue
        if "kit_categories" in program:
            kit = kit_category(yearly_kwh, prosol)
            if kit and kit["kwp_min"] < kwp <= kit["kwp_max"]:
                return min(program["subsidy_dt"], price_dt)
            continue
        return min(price_dt * program["subsidy_rate_of_price"], program["subsidy_cap_dt"])
    return 0.0


def compute_offer(option: SystemOption, usage: MonthlyUsage, settings: Settings,
                  tariffs: dict, prosol: dict, production_share: list[float]) -> OfferResult:
    """Price, subsidy, savings and payback of one system option."""
    price = round(option.kwp * settings.price_per_kwp_dt * (1 + settings.margin), 3)
    help_dt = round(subsidy(price, sum(usage.kwh), option.kwp, prosol), 3)
    net = round(price - help_dt, 3)
    savings = yearly_savings(usage, option.production_kwh, production_share, tariffs)
    return OfferResult(
        option=option,
        price_dt=price,
        subsidy_dt=help_dt,
        net_price_dt=net,
        monthly_savings_dt=round(savings / 12, 3),
        payback_years=round(net / savings, 1) if savings > 0 else float("inf"),
    )
