"""Estimate 12 months of consumption from one bill.

A bill covers a period (often 2 to 8 months). The household's consumption changes with the
seasons (air conditioning in summer), so the period is weighted with monthly factors:
    yearly = kWh of the bill / share of the year covered by the period
    month m = yearly x factor(m) / sum(factors)
"""
from datetime import date, timedelta

from solarpilot.errors import ValidationError
from solarpilot.models import MonthlyUsage


def _days_per_month(start: date, end: date) -> dict[int, int]:
    """Number of days of the period in each calendar month (1-12), end date included."""
    days: dict[int, int] = {}
    day = start
    while day <= end:
        days[day.month] = days.get(day.month, 0) + 1
        day += timedelta(days=1)
    return days


def estimate_year(kwh: float, start: date, end: date, factors: list[float]) -> MonthlyUsage:
    """Spread one bill's consumption over 12 months using seasonal factors (January first)."""
    if kwh <= 0:
        raise ValidationError("The consumption must be greater than 0 kWh.")
    if end < start:
        raise ValidationError("The end of the period is before its start.")
    if len(factors) != 12:
        raise ValidationError("12 monthly factors are needed.")

    total_factor = sum(factors)
    month_lengths = [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]
    # Share of the yearly consumption that falls inside the billing period.
    covered = sum(n / month_lengths[m - 1] * factors[m - 1]
                  for m, n in _days_per_month(start, end).items()) / total_factor
    covered = min(covered, 1.0) if (end - start).days < 366 else covered
    yearly = kwh / covered
    return MonthlyUsage(kwh=[round(yearly * f / total_factor, 1) for f in factors])
