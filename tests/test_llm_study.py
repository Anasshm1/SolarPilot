"""The benchmark end to end on the real sample photos, with fake models (no network, no cost)."""
import json

from benchmarks.llm_study import load_ground_truth, run_study
from solarpilot.config import DATA_DIR
from solarpilot.errors import LLMError
from solarpilot.models import LLMResponse

SAMPLES = DATA_DIR / "samples"


class FakeClient:
    """Answers with the true values, optionally changed for some files."""

    def __init__(self, truth, changes=None, fail=False):
        self.by_image = {(SAMPLES / path).read_bytes(): path for path in truth}
        self.truth, self.changes, self.fail = truth, changes or {}, fail

    def complete(self, prompt, images, json_schema=None):
        if self.fail:
            raise LLMError("fake: model not found")
        path = self.by_image[images[0]]
        answer = dict(self.truth[path]["expected"])
        answer.update(self.changes.get(path, {}))
        return LLMResponse(json.dumps(answer), input_tokens=1500, output_tokens=300,
                           cost_usd=0.001, latency_s=2.0, served_model="fake")


def test_study_scores_and_suggests_the_right_model(tmp_path):
    truth = load_ground_truth()
    assert len(truth) == 8
    models = [
        {"provider": "fake", "model": "perfect"},
        # Reads one tranche instead of the total, and the gas line instead of electricity.
        {"provider": "fake", "model": "confused",
         "changes": {"bills/bill_03.jpg": {"electricity_kwh": 1600},
                     "edge_cases/abnormal_01.jpg": {"electricity_kwh": 13000}}},
        {"provider": "fake", "model": "broken", "fail": True},
    ]
    clients = {m["model"]: FakeClient(truth, m.get("changes"), m.get("fail", False)) for m in models}

    summaries = run_study(models, truth, runs=1, out_dir=tmp_path,
                          client_factory=lambda m: clients[m["model"]])
    by_model = {s["model"]: s for s in summaries}

    assert by_model["perfect"]["bill_accuracy"] == 1.0
    assert by_model["perfect"]["edge_case_accuracy"] == 1.0
    assert (by_model["perfect"]["kwh_correct"], by_model["perfect"]["kwh_total"]) == (4, 4)
    assert by_model["confused"]["kwh_correct"] == 3
    assert by_model["confused"]["edge_case_accuracy"] < 1.0
    assert by_model["broken"]["errors"] == 8

    summary = (tmp_path / "summary.md").read_text(encoding="utf-8")
    assert "Suggested model: **perfect**" in summary
    assert "broken: fake: model not found" in summary
    assert len((tmp_path / "raw.jsonl").read_text(encoding="utf-8").splitlines()) == 24
    assert (tmp_path / "summary.csv").exists()
