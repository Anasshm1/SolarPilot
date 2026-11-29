"""Search the PROSOL FAQ (data/docs/prosol_faq.md) for the assistant.

Keyword search in pure Python: the FAQ is small, so no vector database is needed, and known
answers are found without calling the AI. Rare words count more than common ones (IDF).
"""
import math
import re
import unicodedata
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from solarpilot.config import DATA_DIR

FAQ_PATH = DATA_DIR / "docs" / "prosol_faq.md"

STOPWORDS = {
    # French
    "le", "la", "les", "l", "un", "une", "des", "de", "du", "d", "et", "ou", "a", "au", "aux", "en",
    "est", "c", "ce", "ces", "que", "qu", "qui", "quoi", "je", "j", "tu", "il", "on", "nous", "vous",
    "mon", "ma", "mes", "votre", "vos", "pour", "par", "sur", "avec", "dans", "pas", "ne", "se", "sa",
    "son", "y", "faut", "faire", "peut", "comment", "quel", "quelle", "quels", "quelles",
    "bonjour", "svp", "merci", "elle", "si", "plus", "moins", "combien",
    # darija, Latin and Arabic letters (with "what" and "how much")
    "el", "fi", "w", "ya", "ech", "bech", "nheb", "n7eb", "ena", "inti", "enti", "3la", "ala", "mta3",
    "mte3", "chnowa", "chnoua", "chnia", "9adech", "9addech", "kadech", "qadech",
    "شنوة", "شنوه", "شنية", "شنيه", "قداش",
}


@dataclass(frozen=True)
class Entry:
    question: str
    words: frozenset[str]          # words of the question and of the "Mots :" line
    answer: str
    source: str


ARABIC_LETTERS = f"{chr(0x621)}-{chr(0x64A)}"


def _stem(word: str) -> str:
    if word[0] >= chr(0x621):                        # Arabic: without the article "ال", one form of "ة"
        word = word.replace("ة", "ه")
        return word[2:] if word.startswith("ال") and len(word) > 3 else word
    return word[:-1] if len(word) > 4 and word.endswith("s") else word      # French plural


def words(text: str) -> list[str]:
    """Lowercase words without accents, plurals or Arabic article, without small common words."""
    text = unicodedata.normalize("NFKD", text.lower())
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    tokens = re.findall(rf"[a-z0-9]+|[{ARABIC_LETTERS}]+", text)
    return [_stem(t) for t in tokens if t not in STOPWORDS]


@lru_cache
def load(path: Path = FAQ_PATH) -> tuple[Entry, ...]:
    entries = []
    for block in path.read_text(encoding="utf-8").split("\n## ")[1:]:
        lines = [line.strip() for line in block.strip().splitlines() if line.strip()]
        question = lines[0]
        keywords = next((line.split(":", 1)[1] for line in lines if line.startswith("Mots :")), "")
        source = next((line.split(":", 1)[1].strip() for line in lines if line.startswith("Source :")), "")
        answer = " ".join(line for line in lines[1:] if not line.startswith(("Mots :", "Source :")))
        entries.append(Entry(question, frozenset(words(question) + words(keywords)), answer, source))
    return tuple(entries)


def _idf(entries: tuple[Entry, ...]) -> dict[str, float]:
    count: dict[str, int] = {}
    for entry in entries:
        for word in entry.words:
            count[word] = count.get(word, 0) + 1
    return {word: math.log(1 + len(entries) / n) for word, n in count.items()}


def search(query: str, k: int = 3) -> list[tuple[Entry, float]]:
    """The k best entries with their score (0 to 1: share of the question's words found)."""
    entries = load()
    idf = _idf(entries)
    rare = math.log(1 + len(entries))                   # weight of a word unknown to the FAQ
    query_words = set(words(query))
    total = sum(idf.get(w, rare) for w in query_words)
    if not total:
        return []
    scored = [(e, sum(idf[w] for w in query_words & e.words) / total) for e in entries]
    scored = [(e, score) for e, score in scored if score > 0]
    return sorted(scored, key=lambda pair: -pair[1])[:k]
