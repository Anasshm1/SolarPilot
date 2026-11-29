"""LLMClient: the only class the rest of the code uses to call an LLM."""
from __future__ import annotations

import csv
import json
import time
from datetime import datetime
from pathlib import Path

from solarpilot import config
from solarpilot.errors import LLMError
from solarpilot.llm import cache as llm_cache
from solarpilot.llm import providers
from solarpilot.llm.images import prepare_attachment
from solarpilot.models import LLMResponse


def load_models(path: Path = config.LLM_MODELS_PATH) -> list[dict]:
    """Model catalog with prices (data/llm_models.json)."""
    return json.loads(path.read_text(encoding="utf-8"))["models"]


def find_model(model: str) -> dict | None:
    return next((m for m in load_models() if m["model"] == model), None)


class LLMClient:
    def __init__(self, provider: str, model: str, options: dict | None = None,
                 log_path: Path | None = config.LLM_LOG_PATH):
        self.provider = provider
        self.model = model
        self.options = options or {}
        info = find_model(model) or {}
        self.price_in = float(info.get("input_usd_per_mtok", 0.0))
        self.price_out = float(info.get("output_usd_per_mtok", 0.0))
        self.log_path = log_path

    def complete(self, prompt: str, images: list[bytes] = (),
                 json_schema: dict | None = None) -> LLMResponse:
        """Send a prompt with images or PDF files; return the answer with tokens, cost and latency."""
        prepared = [prepare_attachment(image) for image in images]
        start = time.perf_counter()
        try:
            raw = providers.call(self.provider, self.model, prompt, prepared,
                                 json_schema, self.options)
        except LLMError as exc:
            self._log(None, time.perf_counter() - start, error=str(exc))
            raise
        latency = time.perf_counter() - start
        cost = (raw.input_tokens * self.price_in + raw.output_tokens * self.price_out) / 1_000_000
        response = LLMResponse(raw.text, raw.input_tokens, raw.output_tokens, cost, latency,
                               raw.served_model, raw.fallback_used)
        self._log(response, latency)
        return response

    def complete_json(self, prompt: str, images: list[bytes] = (),
                      json_schema: dict | None = None, cache: bool = False) -> dict:
        """Like complete(), but return the parsed JSON object. Retries once on invalid JSON.

        cache=True: an identical request (same prompt, same files) is answered from the saved
        result, without calling the API. Use it for document reading, not for conversations."""
        images = list(images)
        key = llm_cache.make_key(self.provider, self.model, prompt, images, json_schema) if cache else ""
        if cache and (saved := llm_cache.get(key)) is not None:
            return saved
        last_error: Exception | None = None
        for _ in range(2):
            response = self.complete(prompt, images, json_schema)
            try:
                data = parse_json(response.text)
            except ValueError as exc:
                last_error = exc
                continue
            if cache:
                llm_cache.put(key, data)
            return data
        raise LLMError(f"invalid JSON after retry: {last_error}")

    def _log(self, response: LLMResponse | None, latency: float, error: str = "") -> None:
        if self.log_path is None:
            return
        is_new = not self.log_path.exists()
        with self.log_path.open("a", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            if is_new:
                writer.writerow(["time", "provider", "model", "served_model", "input_tokens",
                                 "output_tokens", "cost_usd", "latency_s", "error"])
            writer.writerow([
                datetime.now().isoformat(timespec="seconds"), self.provider, self.model,
                response.served_model if response else "",
                response.input_tokens if response else 0,
                response.output_tokens if response else 0,
                f"{response.cost_usd:.6f}" if response else "0",
                f"{latency:.2f}", error,
            ])


def parse_json(text: str) -> dict:
    """Extract the JSON object from an answer (tolerates ```json fences and extra text)."""
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end < start:
        raise ValueError("no JSON object in the answer")
    data = json.loads(text[start:end + 1])
    if not isinstance(data, dict):
        raise ValueError("the JSON answer is not an object")
    return data


def get_client() -> LLMClient:
    """Client for the provider and model chosen in .env."""
    if not config.LLM_PROVIDER or not config.LLM_MODEL:
        raise LLMError("LLM_PROVIDER and LLM_MODEL are not set in .env")
    return LLMClient(config.LLM_PROVIDER, config.LLM_MODEL)
