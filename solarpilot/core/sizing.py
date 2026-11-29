"""Size the PV system: how many kWp and panels to cover a share of the yearly consumption."""
import math

from solarpilot.errors import ValidationError
from solarpilot.models import SystemOption


def size_options(yearly_kwh: float, yield_kwh_per_kwp: float, panel_watt: int,
                 coverages: tuple[float, ...] = (0.5, 0.8, 1.0),
                 max_kwp: float | None = None,
                 max_panels: int | None = None) -> list[SystemOption]:
    """One option per coverage rate. Panels are rounded up, then limited by `max_kwp`
    (subscribed power) and `max_panels` (roof). Identical options are removed."""
    if yearly_kwh <= 0 or yield_kwh_per_kwp <= 0 or panel_watt <= 0:
        raise ValidationError("Consumption, yield and panel power must be greater than 0.")

    limit = math.inf
    if max_kwp is not None:
        limit = min(limit, math.floor(max_kwp * 1000 / panel_watt))
    if max_panels is not None:
        limit = min(limit, max_panels)

    options: list[SystemOption] = []
    for coverage in coverages:
        panels = math.ceil(yearly_kwh * coverage / yield_kwh_per_kwp * 1000 / panel_watt)
        panels = int(max(1, min(panels, limit)))
        if any(o.panels == panels for o in options):
            continue
        kwp = round(panels * panel_watt / 1000, 2)
        options.append(SystemOption(coverage=coverage, kwp=kwp, panels=panels,
                                    production_kwh=round(kwp * yield_kwh_per_kwp)))
    return options
