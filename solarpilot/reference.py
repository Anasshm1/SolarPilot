"""Load the reference data files (tariffs, PROSOL rules, solar data, default settings).

The calculation modules in core/ receive these dictionaries as arguments and never read files.
"""
import json
from functools import lru_cache

from solarpilot.config import DATA_DIR
from solarpilot.models import Settings


@lru_cache
def _load(name: str) -> dict:
    return json.loads((DATA_DIR / name).read_text(encoding="utf-8"))


def tariffs() -> dict:
    return _load("tariffs.json")


def prosol() -> dict:
    return _load("prosol.json")


def solar() -> dict:
    return _load("solar.json")


def default_settings() -> Settings:
    d = {k: v for k, v in _load("defaults.json").items() if not k.startswith("_")}
    d["site_photos"] = list(d.get("site_photos", []))
    return Settings(**d)


def yield_for_region(region: str) -> float:
    """Yearly production per kWp for a governorate (center of Tunisia if unknown)."""
    data = solar()
    zone = data["regions"].get(region, "center")
    return float(data["yield_kwh_per_kwp"][zone])
