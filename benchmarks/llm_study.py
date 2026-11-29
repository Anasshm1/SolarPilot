"""Compare vision LLM APIs on the sample STEG bills: accuracy, speed, tokens and cost.

Every model gets the same prompt, schema and images as the app (solarpilot.ai.bill_reader).
Answers are scored against data/samples/ground_truth.json.

Usage, from the project folder:
    .venv\\Scripts\\python -m benchmarks.llm_study --list
    .venv\\Scripts\\python -m benchmarks.llm_study                       # every model with an API key
    .venv\\Scripts\\python -m benchmarks.llm_study --models claude-haiku-5-5 gpt-6-luna --runs 2

Results go to benchmarks/results/<date_time>/: raw.jsonl (every answer), summary.csv, summary.md.
"""
from __future__ import annotations

import argparse
import csv
import json
import statistics
import sys
from datetime import datetime
from pathlib import Path
from typing import Callable

from benchmarks.scoring import score
from solarpilot.ai.bill_reader import BILL_SCHEMA, bill_prompt
from solarpilot.config import DATA_DIR, ROOT_DIR
from solarpilot.errors import SolarPilotError
from solarpilot.llm.client import LLMClient, load_models, parse_json
from solarpilot.llm.providers import ENV_KEYS, has_credentials

SAMPLES_DIR = DATA_DIR / "samples"
RESULTS_DIR = ROOT_DIR / "benchmarks" / "results"
KEY_FIELD = "electricity_kwh"                  # the value the sizing depends on
EST_INPUT_TOKENS, EST_OUTPUT_TOKENS = 3000, 2000   # generous estimate per bill, for the cost warning

# Rule used to suggest a model (written in summary.md, can be changed):
MIN_BILL_ACCURACY = 0.90
MAX_MEDIAN_SECONDS = 15.0


def load_ground_truth(samples_dir: Path = SAMPLES_DIR) -> dict[str, dict]:
    data = json.loads((samples_dir / "ground_truth.json").read_text(encoding="utf-8"))
    return {path: info for path, info in data["files"].items() if (samples_dir / path).exists()}


def run_one(client, prompt: str, image: bytes, expected: dict) -> dict:
    """Send one bill to one model and score the answer."""
    record: dict = {"error": None, "valid_json": False, "answer": None}
    try:
        response = client.complete(prompt, [image], BILL_SCHEMA)
    except SolarPilotError as exc:
        record["error"] = str(exc)
        record["scores"] = score(expected, None)
        return record
    record.update(latency_s=round(response.latency_s, 2), input_tokens=response.input_tokens,
                  output_tokens=response.output_tokens, cost_usd=response.cost_usd,
                  served_model=response.served_model, fallback_used=response.fallback_used,
                  text=response.text)
    try:
        record["answer"] = parse_json(response.text)
        record["valid_json"] = True
    except ValueError:
        pass
    record["scores"] = score(expected, record["answer"])
    return record


def run_study(models: list[dict], truth: dict[str, dict], runs: int, out_dir: Path,
              client_factory: Callable[[dict], object] | None = None,
              samples_dir: Path = SAMPLES_DIR) -> list[dict]:
    """Run every model on every sample; write raw.jsonl, summary.csv and summary.md."""
    client_factory = client_factory or (
        lambda m: LLMClient(m["provider"], m["model"], m.get("options"), log_path=None))
    prompt = bill_prompt()
    out_dir.mkdir(parents=True, exist_ok=True)
    summaries = []
    with (out_dir / "raw.jsonl").open("w", encoding="utf-8") as raw_file:
        for model in models:
            client = client_factory(model)
            records = []
            for path, info in truth.items():
                image = (samples_dir / path).read_bytes()
                for run in range(1, runs + 1):
                    print(f"  {model['model']:<24} {path:<28} run {run} ... ", end="", flush=True)
                    record = run_one(client, prompt, image, info["expected"])
                    record.update(model=model["model"], provider=model["provider"], file=path,
                                  set=path.split("/")[0], run=run)
                    records.append(record)
                    raw_file.write(json.dumps(record, ensure_ascii=False) + "\n")
                    raw_file.flush()
                    status = (f"error: {record['error'][:60]}" if record["error"] else
                              f"{sum(record['scores'].values())}/{len(record['scores'])} correct, "
                              f"{record['latency_s']} s")
                    print(status, flush=True)
            summaries.append(summarize(model, records))
    write_summary(summaries, out_dir)
    return summaries


def _accuracy(records: list[dict]) -> float | None:
    total = sum(len(r["scores"]) for r in records)
    correct = sum(sum(r["scores"].values()) for r in records)
    return correct / total if total else None


def summarize(model: dict, records: list[dict]) -> dict:
    bills = [r for r in records if r["set"] == "bills"]
    edge_cases = [r for r in records if r["set"] != "bills"]
    kwh = [r["scores"][KEY_FIELD] for r in bills if KEY_FIELD in r["scores"]]
    done = [r for r in records if not r["error"]]
    cost = statistics.mean(r["cost_usd"] for r in done) if done else None
    return {
        "model": model["model"],
        "provider": model["provider"],
        "bill_accuracy": _accuracy(bills),
        "kwh_correct": sum(kwh),
        "kwh_total": len(kwh),
        "edge_case_accuracy": _accuracy(edge_cases),
        "valid_json": sum(r["valid_json"] for r in records),
        "requests": len(records),
        "errors": len(records) - len(done),
        "fallbacks": sum(1 for r in done if r.get("fallback_used")),
        "median_latency_s": statistics.median(r["latency_s"] for r in done) if done else None,
        "avg_input_tokens": round(statistics.mean(r["input_tokens"] for r in done)) if done else None,
        "avg_output_tokens": round(statistics.mean(r["output_tokens"] for r in done)) if done else None,
        "cost_per_bill_usd": cost,
        "cost_per_1000_bills_usd": cost * 1000 if cost is not None else None,
        "first_error": next((r["error"] for r in records if r["error"]), ""),
    }


def suggest(summaries: list[dict]) -> dict | None:
    """Cheapest model that reads every kWh correctly, is accurate enough, fast and error-free."""
    eligible = [s for s in summaries
                if s["errors"] == 0 and s["kwh_total"] and s["kwh_correct"] == s["kwh_total"]
                and (s["bill_accuracy"] or 0) >= MIN_BILL_ACCURACY
                and (s["median_latency_s"] or 1e9) <= MAX_MEDIAN_SECONDS]
    return min(eligible, key=lambda s: s["cost_per_bill_usd"], default=None)


def _pct(value) -> str:
    return "–" if value is None else f"{value:.0%}"


def _num(value, fmt: str) -> str:
    return "–" if value is None else format(value, fmt)


def write_summary(summaries: list[dict], out_dir: Path) -> str:
    ordered = sorted(summaries, key=lambda s: (-(s["bill_accuracy"] or 0),
                                               s["cost_per_bill_usd"] or 1e9))
    with (out_dir / "summary.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(ordered[0]))
        writer.writeheader()
        writer.writerows(ordered)

    lines = [
        f"# Bill reading benchmark – {datetime.now():%Y-%m-%d %H:%M}",
        "",
        "| Model | Provider | Bill fields correct | kWh correct | Edge cases | Valid JSON | Errors "
        "| Median time (s) | Tokens in / out | Cost per bill ($) | Cost per 1,000 bills ($) |",
        "|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for s in ordered:
        tokens = "–" if s["avg_input_tokens"] is None else f"{s['avg_input_tokens']} / {s['avg_output_tokens']}"
        lines.append(
            f"| {s['model']} | {s['provider']} | {_pct(s['bill_accuracy'])} "
            f"| {s['kwh_correct']}/{s['kwh_total']} | {_pct(s['edge_case_accuracy'])} "
            f"| {s['valid_json']}/{s['requests']} | {s['errors']} "
            f"| {_num(s['median_latency_s'], '.1f')} | {tokens} "
            f"| {_num(s['cost_per_bill_usd'], '.4f')} | {_num(s['cost_per_1000_bills_usd'], '.2f')} |")

    best = suggest(summaries)
    lines += ["", f"Rule: cheapest model with every kWh correct, at least {MIN_BILL_ACCURACY:.0%} of "
                  f"bill fields correct, no errors and a median time of {MAX_MEDIAN_SECONDS:.0f} s or less.",
              f"Suggested model: **{best['model']}**" if best else "Suggested model: none meets the rule."]
    errors = [s for s in ordered if s["first_error"]]
    if errors:
        lines += ["", "Errors:"] + [f"- {s['model']}: {s['first_error']}" for s in errors]
    if any(s["fallbacks"] for s in ordered):
        lines += ["", "Some Claude requests were answered by a fallback model: see raw.jsonl."]
    text = "\n".join(lines) + "\n"
    (out_dir / "summary.md").write_text(text, encoding="utf-8")
    return text


def _list_models(models: list[dict]) -> None:
    print(f"{'Model':<24} {'Provider':<10} {'In $/M':>7} {'Out $/M':>8}  {'Tested':<6}  API key")
    for m in models:
        key = "set" if has_credentials(m["provider"]) else f"missing ({ENV_KEYS[m['provider']][0]})"
        print(f"{m['model']:<24} {m['provider']:<10} {m['input_usd_per_mtok']:>7.2f} "
              f"{m['output_usd_per_mtok']:>8.2f}  {'yes' if m.get('benchmark') else 'no':<6}  {key}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Compare LLM APIs on the sample STEG bills.")
    parser.add_argument("--models", nargs="+", help="model ids to test (default: every tested model with an API key)")
    parser.add_argument("--runs", type=int, default=1, help="runs per bill (default 1)")
    parser.add_argument("--list", action="store_true", help="list the models and API keys, then stop")
    parser.add_argument("--yes", action="store_true", help="do not ask for confirmation")
    args = parser.parse_args(argv)

    catalog = load_models()
    if args.list:
        _list_models(catalog)
        return 0

    if args.models:
        unknown = set(args.models) - {m["model"] for m in catalog}
        if unknown:
            print(f"Unknown model(s): {', '.join(sorted(unknown))}. Add them to data/llm_models.json.")
            return 1
        selected = [m for m in catalog if m["model"] in args.models]
    else:
        selected = [m for m in catalog if m.get("benchmark")]

    models = [m for m in selected if has_credentials(m["provider"])]
    for m in selected:
        if m not in models:
            print(f"Skipped {m['model']}: no API key ({ENV_KEYS[m['provider']][0]} in .env)")
    if not models:
        print("No model to test. Add at least one API key to .env (see .env.example).")
        return 1

    truth = load_ground_truth()
    requests = len(models) * len(truth) * args.runs
    max_cost = sum(len(truth) * args.runs * (EST_INPUT_TOKENS * m["input_usd_per_mtok"]
                                             + EST_OUTPUT_TOKENS * m["output_usd_per_mtok"]) / 1e6
                   for m in models)
    print(f"{len(models)} model(s) x {len(truth)} photo(s) x {args.runs} run(s) = {requests} requests, "
          f"estimated cost at most ${max_cost:.2f}.")
    if not args.yes and input("Continue? [y/N] ").strip().lower() != "y":
        return 1

    out_dir = RESULTS_DIR / datetime.now().strftime("%Y-%m-%d_%H%M%S")
    run_study(models, truth, args.runs, out_dir)
    print()
    print((out_dir / "summary.md").read_text(encoding="utf-8"))
    print(f"Results saved in {out_dir}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
