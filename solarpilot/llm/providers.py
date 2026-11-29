"""One adapter per LLM provider. Each adapter sends a prompt with images and returns the text
answer and the token usage. Provider SDKs are imported only when their adapter is used.

Credentials come from the environment (loaded from .env by solarpilot.config):
    anthropic: ANTHROPIC_API_KEY   openai: OPENAI_API_KEY
    google:    GEMINI_API_KEY      mistral: MISTRAL_API_KEY
"""
from __future__ import annotations

import base64
import os
import time
from dataclasses import dataclass

from solarpilot.errors import LLMError

ENV_KEYS = {
    "anthropic": ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN"),
    "openai": ("OPENAI_API_KEY",),
    "google": ("GEMINI_API_KEY", "GOOGLE_API_KEY"),
    "mistral": ("MISTRAL_API_KEY",),
}

# Claude models that support the server-side refusal fallback. Haiku 5.5 has none.
_ANTHROPIC_FALLBACK_MODELS = {"claude-opus-5-5", "claude-sonnet-5-5", "claude-fable-5-2"}

Image = tuple[bytes, str]          # (image or PDF bytes, media type)
PDF = "application/pdf"


@dataclass
class RawResult:
    text: str
    input_tokens: int
    output_tokens: int
    served_model: str
    fallback_used: bool = False


def has_credentials(provider: str) -> bool:
    return any(os.getenv(name) for name in ENV_KEYS.get(provider, ()))


def call(provider: str, model: str, prompt: str, images: list[Image],
         json_schema: dict | None = None, options: dict | None = None) -> RawResult:
    """Send one request. `json_schema` asks for a JSON answer; `options` may hold {"effort": ...}."""
    adapters = {"anthropic": _anthropic, "openai": _openai, "google": _google, "mistral": _mistral}
    if provider not in adapters:
        raise LLMError(f"Unknown provider: {provider}")
    return adapters[provider](model, prompt, images, json_schema, options or {})


_clients: dict[str, object] = {}

# Temporary errors (rate limit, overloaded server) are retried after these waits, in seconds.
# The Anthropic and OpenAI SDKs already retry them on their own.
TRANSIENT_STATUS = {429, 500, 502, 503, 504}
RETRY_WAITS = (2, 5, 10)
REQUEST_TIMEOUT_S = 90       # a request that takes longer is stopped and counted as an error


def _with_retries(send, status_of):
    """Call send(); retry when status_of(error) is a temporary HTTP status."""
    for wait in (*RETRY_WAITS, None):
        try:
            return send()
        except Exception as exc:
            if wait is None or status_of(exc) not in TRANSIENT_STATUS:
                raise
            time.sleep(wait)


def _b64(data: bytes) -> str:
    return base64.standard_b64encode(data).decode("ascii")


# ---------------------------------------------------------------- Anthropic (Claude)
def _anthropic(model, prompt, images, json_schema, options) -> RawResult:
    import anthropic

    if "anthropic" not in _clients:
        _clients["anthropic"] = anthropic.Anthropic(timeout=REQUEST_TIMEOUT_S)
    client = _clients["anthropic"]
    content = [
        {"type": "document" if mime == PDF else "image",
         "source": {"type": "base64", "media_type": mime, "data": _b64(data)}}
        for data, mime in images
    ]
    content.append({"type": "text", "text": prompt})
    params = {"model": model, "max_tokens": 16000, "messages": [{"role": "user", "content": content}]}

    output_config = {}
    if json_schema is not None:
        output_config["format"] = {"type": "json_schema", "schema": json_schema}
    if options.get("effort"):
        output_config["effort"] = options["effort"]
    if output_config:
        params["output_config"] = output_config

    try:
        if model in _ANTHROPIC_FALLBACK_MODELS:
            # If a safety classifier declines the request, the API re-runs it on a fallback model.
            response = client.beta.messages.create(
                betas=["server-side-fallback-2026-07-01"], fallbacks="default", **params)
        else:
            response = client.messages.create(**params)
    except anthropic.NotFoundError as exc:
        raise LLMError(f"anthropic: model not found ({model})") from exc
    except anthropic.AuthenticationError as exc:
        raise LLMError("anthropic: invalid API key") from exc
    except anthropic.RateLimitError as exc:
        raise LLMError("anthropic: rate limited, try again later") from exc
    except anthropic.APIStatusError as exc:
        raise LLMError(f"anthropic: API error {exc.status_code}: {exc.message}") from exc
    except anthropic.APIConnectionError as exc:
        raise LLMError("anthropic: network error") from exc

    if response.stop_reason == "refusal":
        raise LLMError("anthropic: request declined")
    if response.stop_reason == "max_tokens":
        raise LLMError("anthropic: answer cut off (max_tokens)")

    text = next((block.text for block in response.content if block.type == "text"), "")
    iterations = getattr(response.usage, "iterations", None) or []
    fallback_used = any(getattr(entry, "type", "") == "fallback_message" for entry in iterations)
    return RawResult(text, response.usage.input_tokens, response.usage.output_tokens,
                     response.model, fallback_used)


# ---------------------------------------------------------------- OpenAI (GPT), Responses API
def _openai(model, prompt, images, json_schema, options) -> RawResult:
    import openai

    if "openai" not in _clients:
        _clients["openai"] = openai.OpenAI(timeout=REQUEST_TIMEOUT_S)
    client = _clients["openai"]
    content = [{"type": "input_text", "text": prompt}]
    content += [{"type": "input_file", "filename": "document.pdf", "file_data": f"data:{mime};base64,{_b64(data)}"}
                if mime == PDF else
                {"type": "input_image", "image_url": f"data:{mime};base64,{_b64(data)}"}
                for data, mime in images]
    params = {"model": model, "input": [{"role": "user", "content": content}]}
    if json_schema is not None:
        params["text"] = {"format": {"type": "json_object"}}
    if options.get("effort"):
        params["reasoning"] = {"effort": options["effort"]}

    try:
        response = client.responses.create(**params)
    except openai.NotFoundError as exc:
        raise LLMError(f"openai: model not found ({model})") from exc
    except openai.AuthenticationError as exc:
        raise LLMError("openai: invalid API key") from exc
    except openai.RateLimitError as exc:
        raise LLMError("openai: rate limited or no credit left") from exc
    except openai.APIStatusError as exc:
        raise LLMError(f"openai: API error {exc.status_code}: {exc.message}") from exc
    except openai.APIConnectionError as exc:
        raise LLMError("openai: network error") from exc

    usage = response.usage
    return RawResult(response.output_text or "", usage.input_tokens, usage.output_tokens,
                     response.model)


# ---------------------------------------------------------------- Google (Gemini)
def _google(model, prompt, images, json_schema, options) -> RawResult:
    from google import genai
    from google.genai import errors, types

    if "google" not in _clients:
        _clients["google"] = genai.Client(
            http_options=types.HttpOptions(timeout=REQUEST_TIMEOUT_S * 1000))   # milliseconds
    client = _clients["google"]
    contents = [types.Part.from_bytes(data=data, mime_type=mime) for data, mime in images]
    contents.append(prompt)
    config = (types.GenerateContentConfig(response_mime_type="application/json",
                                          response_json_schema=json_schema)
              if json_schema is not None else None)

    try:
        response = _with_retries(
            lambda: client.models.generate_content(model=model, contents=contents, config=config),
            # A daily quota does not come back within seconds: do not retry it.
            lambda exc: None if "per day" in str(exc).lower() else getattr(exc, "code", None))
    except errors.APIError as exc:
        raise LLMError(f"google: API error {exc.code}: {exc.message}") from exc

    usage = response.usage_metadata
    output_tokens = (usage.candidates_token_count or 0) + (usage.thoughts_token_count or 0)
    return RawResult(response.text or "", usage.prompt_token_count or 0, output_tokens,
                     getattr(response, "model_version", None) or model)


# ---------------------------------------------------------------- Mistral
def _mistral(model, prompt, images, json_schema, options) -> RawResult:
    from mistralai.client import Mistral

    if "mistral" not in _clients:
        _clients["mistral"] = Mistral(api_key=os.environ.get("MISTRAL_API_KEY", ""))
    client = _clients["mistral"]
    content = [{"type": "text", "text": prompt}]
    if any(mime == PDF for _, mime in images):
        raise LLMError("mistral: PDF files are not supported by this adapter")
    content += [{"type": "image_url", "image_url": f"data:{mime};base64,{_b64(data)}"}
                for data, mime in images]
    params = {"model": model, "messages": [{"role": "user", "content": content}]}
    if json_schema is not None:
        params["response_format"] = {"type": "json_object"}

    try:
        response = _with_retries(lambda: client.chat.complete(**params,
                                                              timeout_ms=REQUEST_TIMEOUT_S * 1000),
                                 lambda exc: getattr(exc, "status_code", None))
    except Exception as exc:  # the Mistral SDK has no common base class for API errors
        raise LLMError(f"mistral: {exc}") from exc

    message = response.choices[0].message.content
    if not isinstance(message, str):   # list of content chunks
        message = "".join(getattr(chunk, "text", "") for chunk in message or [])
    return RawResult(message, response.usage.prompt_tokens, response.usage.completion_tokens,
                     response.model or model)
