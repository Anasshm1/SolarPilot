"""AI check of a document sent for the PROSOL file (photo or PDF): which document it is, whether it
is readable, complete and signed, and whose name is on it.

The AI only helps; rules decide, and the installer always has the last word:
- unreadable, another document than expected, cut, or a form without signature -> "rejected" with
  the reason, so the customer can send a better one at once (the installer can still validate it);
- otherwise -> "warning": the installer checks it, with what the AI saw.
The customer's name is compared here, in Python: it is never sent in the prompt.
"""
import re
import unicodedata

from solarpilot.core.documents import ALL_DOCS, DOC_LABELS
from solarpilot.llm.client import LLMClient, get_client
from solarpilot.llm.prompts import load_prompt
from solarpilot.models import DocumentCheck

AI_PREFIX = "Vérification IA"
SIGNED_DOCS = {"connection_request", "contract", "adhesion_form", "consumption_form"}

DOCUMENT_SCHEMA = {
    "type": "object",
    "properties": {
        "document_type": {"type": "string", "enum": [*ALL_DOCS, "other"]},
        "readable": {"type": "boolean"},
        "complete": {"type": "boolean"},
        "signed": {"anyOf": [{"type": "boolean"}, {"type": "null"}]},
        "name_on_document": {"anyOf": [{"type": "string"}, {"type": "null"}]},
        "problems": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["document_type", "readable", "complete", "signed", "name_on_document", "problems"],
    "additionalProperties": False,
}

_NOT_NAMES = {"mr", "mme", "mlle", "monsieur", "madame", "ben", "bin", "bent", "ep", "epouse"}


def document_prompt(expected: str) -> str:
    return load_prompt("document_check", expected=DOC_LABELS.get(expected, expected))


def _name_words(name: str) -> set[str]:
    text = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()
    return {w for w in re.split(r"[^a-z]+", text) if len(w) >= 3 and w not in _NOT_NAMES}


def same_person(a: str, b: str) -> bool:
    """At least one name word in common ('MR SALEM BEN ALI' and 'Ben Ali Salem')."""
    return bool(_name_words(a) & _name_words(b))


def judge(answer: dict, expected: str, customer_name: str) -> DocumentCheck:
    """Turn the AI answer into a document status, with rules the installer can read."""
    problems = [p.strip() for p in answer.get("problems") or [] if isinstance(p, str) and p.strip()][:3]
    detected = answer.get("document_type")
    reasons = []
    if not answer.get("readable"):
        reasons.append("document illisible")
    elif detected != expected:
        seen = DOC_LABELS[detected].lower() if detected in DOC_LABELS else "un autre document"
        reasons.append(f"ce document ressemble à : {seen}")
    else:
        if not answer.get("complete"):
            reasons.append("document coupé ou incomplet")
        if expected in SIGNED_DOCS and answer.get("signed") is False:
            reasons.append("signature absente")
    if reasons:
        return DocumentCheck(expected, "rejected", f"{AI_PREFIX} : " + " ; ".join(reasons + problems))
    notes = list(problems)
    if expected in SIGNED_DOCS and answer.get("signed") is None:
        notes.append("signature à vérifier")
    name = answer.get("name_on_document")
    if name and customer_name and not same_person(name, customer_name):
        notes.append(f"nom sur le document : {name}")
    return DocumentCheck(expected, "warning",
                         f"{AI_PREFIX} : " + (" ; ".join(notes) if notes else "aucun problème vu"))


def customer_reason(check: DocumentCheck) -> str:
    """The reason of a refusal, for the customer (without the internal prefix)."""
    return check.notes.removeprefix(f"{AI_PREFIX} : ")


def check_document(data: bytes, expected: str, customer_name: str,
                   client: LLMClient | None = None) -> DocumentCheck:
    """Photo or PDF -> status and notes. The answer is saved by file, so a document is read once.
    Raises LLMError when the AI service fails: the caller then leaves it to the installer."""
    client = client or get_client()
    answer = client.complete_json(document_prompt(expected), [data], DOCUMENT_SCHEMA, cache=True)
    return judge(answer, expected, customer_name)
