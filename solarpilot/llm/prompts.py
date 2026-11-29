"""Load prompt templates from the prompts/ folder."""
from solarpilot.config import PROMPTS_DIR


def load_prompt(name: str, **values: str) -> str:
    """Read prompts/<name>.txt and fill in {placeholders}."""
    text = (PROMPTS_DIR / f"{name}.txt").read_text(encoding="utf-8")
    return text.format(**values) if values else text
