"""The assistant of the customer space (French or darija). Rules and FAQ only, no AI.

1. Rules: prices, negotiation and complaints are never answered by the assistant: they go to the
   installer's team ("escalated"). "Where is my file?" is answered from the file's stage.
2. FAQ: only the papers questions (which documents, how to legalize a signature) get the FAQ answer.
Everything else goes to the advisor, with no automatic answer.
"""
from dataclasses import dataclass

from solarpilot.ai import rag
from solarpilot.core import stages
from solarpilot.models import Customer, Settings

FAQ_SCORE = 0.6           # share of the question's words found in a FAQ entry to answer from it


def _keywords(*items: str) -> frozenset[str]:
    """Words as people type them, normalized like the questions (accents, plurals, Arabic article)."""
    return frozenset(w for item in items for w in rag.words(item))


# Words that always go to the installer.
PRICE_WORDS = _keywords("prix", "coûte", "coût", "coûter", "tarif", "devis", "remise", "réduction", "promo",
                        "promotion", "négocier", "négociation", "cher", "payer", "paie", "paye", "soum",
                        "flous", "سوم", "الثمن", "بقداش", "فلوس", "نخلص")
COMPLAINT_WORDS = _keywords("problème", "plainte", "réclamation", "arnaque", "remboursez", "colère", "défaut",
                            "défectueux", "cassé", "mochkla", "machakil", "مشكلة", "مشكل", "خايب")
DATE_WORDS = _keywords("quand", "date", "jour", "semaine", "wa9tech", "waqtech", "imta", "emta",
                       "وقتاش", "امتى", "نهار")
FILE_WORDS = _keywords("dossier", "étape", "avancement", "avancé", "wselt", "ousselt", "وصل", "ملفي")
# The only FAQ entries answered in the customer space: the papers.
SPACE_FAQ = {"Quels documents faut-il donner ?", "Comment faire légaliser ma signature ?"}


@dataclass
class Reply:
    text: str
    needs_installer: bool          # True: the team must answer (price, date, complaint, unknown)
    source: str                    # stage | faq | escalated


def _escalate(settings: Settings) -> Reply:
    advisor = settings.advisor_name or settings.company_name
    return Reply(f"Votre question est transmise à {advisor}, qui vous répond dès que possible.", True, "escalated")


def answer(question: str, settings: Settings, customer: Customer, missing_docs: list[str] | None = None) -> Reply:
    """A question from the customer's space, about their own file."""
    found = set(rag.words(question))
    if found & (PRICE_WORDS | COMPLAINT_WORDS):
        return _escalate(settings)
    if found & FILE_WORDS and not found & DATE_WORDS:
        missing = f" Il vous manque : {', '.join(missing_docs)}." if missing_docs else ""
        stage = stages.get(customer.status).label_for_customer
        return Reply(f"Votre dossier est à l'étape « {stage} »." + missing, False, "stage")
    matches = rag.search(question)
    if matches and matches[0][1] >= FAQ_SCORE and matches[0][0].question in SPACE_FAQ:
        return Reply(matches[0][0].answer, False, "faq")
    return _escalate(settings)
