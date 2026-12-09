"""The roof read from a 360° photo, with a fake AI (no API call): only safe values reach the screen."""
import pytest

from solarpilot.ai.roof_reader import check_roof, read_roof
from solarpilot.errors import UnreadableImageError


class FakeClient:
    def __init__(self, answer: dict):
        self.answer = answer

    def complete_json(self, prompt, images, json_schema=None, cache=False):
        assert "550 W" in prompt and cache
        return self.answer


def answer(**changes) -> dict:
    data = {"is_roof": True, "roof_type": "terrasse", "usable_area_m2": 40, "max_panels": 8, "rows": 2,
            "panels_per_row": 4, "obstacles": ["citerne", "parabole"], "shading": "partielle",
            "shading_source": "mur du voisin", "placement": "Deux rangées au fond, loin de la citerne.",
            "confidence": "moyenne"}
    return data | changes


def test_a_good_reading_is_kept():
    r = read_roof(b"x", 550, FakeClient(answer()))
    assert (r["max_panels"], r["rows"], r["panels_per_row"], r["obstacles"]) == (8, 2, 4, ["citerne", "parabole"])


def test_no_roof_is_refused():
    with pytest.raises(UnreadableImageError):
        read_roof(b"x", 550, FakeClient(answer(is_roof=False)))


def test_never_more_panels_than_the_area_holds():
    # 20 m² of terrace at 4.5 m² per panel: at most 5 panels (with 25 % margin), not 30
    r = check_roof(answer(usable_area_m2=20, max_panels=30, rows=None, panels_per_row=None))
    assert r["max_panels"] == 5


def test_the_area_alone_gives_a_count_and_a_wrong_layout_is_dropped():
    r = check_roof(answer(max_panels=None, usable_area_m2=27, rows=5, panels_per_row=5))
    assert r["max_panels"] == 6 and r["rows"] is None


def test_unknown_words_and_absurd_numbers_are_cleaned():
    r = check_roof(answer(roof_type="dome", max_panels=5000, usable_area_m2=None, shading="?", confidence="sure"))
    assert (r["roof_type"], r["max_panels"], r["shading"], r["confidence"]) == ("inconnu", None, "inconnue", "basse")
