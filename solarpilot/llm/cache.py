"""Save AI answers so that the same request (same document, same prompt) is never paid twice.

Used for document reading (bills, ID cards...), where the answer depends only on the file.
Not used for conversations. Files are stored in storage/llm_cache/ (never published).
"""
import hashlib
import json
import time

from solarpilot import config


def make_key(provider: str, model: str, prompt: str, images: list[bytes], schema: dict | None) -> str:
    h = hashlib.sha256()
    for part in (provider, model, prompt, json.dumps(schema, sort_keys=True) if schema else ""):
        h.update(part.encode("utf-8"))
        h.update(b"\0")
    for image in images:
        h.update(hashlib.sha256(image).digest())
    return h.hexdigest()


def get(key: str) -> dict | None:
    path = config.LLM_CACHE_DIR / f"{key}.json"
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def put(key: str, data: dict) -> None:
    config.LLM_CACHE_DIR.mkdir(parents=True, exist_ok=True)
    (config.LLM_CACHE_DIR / f"{key}.json").write_text(json.dumps(data, ensure_ascii=False),
                                                       encoding="utf-8")


def purge(older_than_days: int, now: float | None = None) -> int:
    """Delete answers saved more than `older_than_days` ago. Returns the number deleted."""
    limit = (now or time.time()) - older_than_days * 86400
    deleted = 0
    for path in config.LLM_CACHE_DIR.glob("*.json"):
        if path.stat().st_mtime < limit:
            path.unlink(missing_ok=True)
            deleted += 1
    return deleted
