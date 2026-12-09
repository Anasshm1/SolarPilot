"""Read the customer's roof from its 360° photo: free area, how many panels fit, obstacles, shade, layout.

The AI only proposes: the installer checks the number of panels on the Devis screen, and that number
limits the sizes of the devis (core/sizing.py, max_panels). A single photo has no scale, so the
answer is an estimate with a confidence level, never a measure.
"""
import math

from solarpilot.errors import UnreadableImageError
from solarpilot.llm.client import LLMClient, get_client
from solarpilot.llm.prompts import load_prompt

MAX_PANELS = 200                  # far above a house roof: anything higher is a reading error
M2_PER_PANEL = {"terrasse": 4.5, "incline": 2.8, "inconnu": 4.5}   # free roof per panel, rows spacing included


def _nullable(json_type: str) -> dict:
    return {"anyOf": [{"type": json_type}, {"type": "null"}]}


ROOF_SCHEMA = {
    "type": "object",
    "properties": {
        "is_roof": {"type": "boolean"},
        "roof_type": {"type": "string", "enum": ["terrasse", "incline", "inconnu"]},
        "usable_area_m2": _nullable("number"),
        "max_panels": _nullable("integer"),
        "rows": _nullable("integer"),
        "panels_per_row": _nullable("integer"),
        "obstacles": {"type": "array", "items": {"type": "string"}},
        "shading": {"type": "string", "enum": ["aucune", "partielle", "forte", "inconnue"]},
        "shading_source": _nullable("string"),
        "placement": {"type": "string"},
        "confidence": {"type": "string", "enum": ["haute", "moyenne", "basse"]},
    },
    "required": ["is_roof", "roof_type", "usable_area_m2", "max_panels", "rows", "panels_per_row", "obstacles",
                 "shading", "shading_source", "placement", "confidence"],
    "additionalProperties": False,
}


def roof_prompt(panel_watt: int) -> str:
    return load_prompt("roof_reader").replace("{panel_watt}", str(panel_watt))


def _count(value, low: int = 0, high: int = MAX_PANELS) -> int | None:
    try:
        n = int(value)
    except (TypeError, ValueError):
        return None
    return n if low <= n <= high else None


def check_roof(data: dict) -> dict:
    """The AI answer made safe for the screen: known words, numbers in range, a panel count that agrees
    with the area and the layout."""
    roof_type = data.get("roof_type") if data.get("roof_type") in M2_PER_PANEL else "inconnu"
    try:
        area = round(float(data["usable_area_m2"]), 1) if data.get("usable_area_m2") is not None else None
    except (TypeError, ValueError):
        area = None
    area = area if area is not None and 0 < area <= 2000 else None
    panels = _count(data.get("max_panels"))
    rows, per_row = _count(data.get("rows"), 1, 50), _count(data.get("panels_per_row"), 1, 50)
    if panels is None and area:                       # the area alone still gives a count
        panels = math.floor(area / M2_PER_PANEL[roof_type])
    if area and panels is not None:                   # never more panels than the area holds
        panels = min(panels, math.floor(area / M2_PER_PANEL[roof_type] * 1.25))
    if rows and per_row and panels is not None and rows * per_row > panels:
        rows = per_row = None                         # a layout that does not match the count is dropped
    shading = data.get("shading") if data.get("shading") in ("aucune", "partielle", "forte") else "inconnue"
    confidence = data.get("confidence") if data.get("confidence") in ("haute", "moyenne") else "basse"
    if panels is None:
        confidence = "basse"
    obstacles = [str(o).strip()[:60] for o in (data.get("obstacles") or []) if str(o).strip()][:8]
    source = str(data.get("shading_source") or "").strip()[:120]
    return {"roof_type": roof_type, "usable_area_m2": area, "max_panels": panels or None,
            "rows": rows, "panels_per_row": per_row, "obstacles": obstacles, "shading": shading,
            "shading_source": source, "placement": str(data.get("placement") or "").strip()[:300],
            "confidence": confidence}


def read_roof(image: bytes, panel_watt: int, client: LLMClient | None = None) -> dict:
    """360° photo of a roof -> checked estimate. Raises UnreadableImageError if no roof is seen,
    LLMError if the API fails."""
    client = client or get_client()
    data = client.complete_json(roof_prompt(panel_watt), [image], ROOF_SCHEMA, cache=True)
    if not data.get("is_roof"):
        raise UnreadableImageError("On ne voit pas de toit sur cette photo.")
    return check_roof(data)
