"""Customer space assistant (rules and FAQ, no AI) and AI document check (fake client). No network."""
import pytest

from solarpilot.ai import agent, rag
from solarpilot.ai.paperwork import check_document, judge, same_person
from solarpilot.llm.images import prepare_attachment
from solarpilot.models import Customer
from solarpilot.reference import default_settings


class FakeClient:
    def __init__(self, answer=None, error=None):
        self.answer, self.error, self.prompts = answer, error, []

    def complete_json(self, prompt, images, json_schema=None, cache=False):
        self.prompts.append(prompt)
        if self.error:
            raise self.error
        return self.answer


UNKNOWN = "Est-ce que ça marche sur une terrasse en béton ?"       # not in the FAQ


def settings():
    s = default_settings()
    s.company_name, s.advisor_name = "Soleil Sousse", "Sami"
    return s


def customer(status="signed"):
    return Customer(7, "MR SALEM BEN ALI", "22123456", "", "", "Sousse", status=status)


# ---------- FAQ ----------

@pytest.mark.parametrize("question, expected", [
    ("Qui peut avoir le kit PROSOL Elec Économique ?", "Qui peut avoir le kit PROSOL Elec Économique ?"),
    ("quels papiers pour le dossier ?", "Quels documents faut-il donner ?"),
    ("9adech el subvention ?", "Combien est la subvention ?"),
    ("قداش الدعم", "Combien est la subvention ?"),
    ("je suis locataire", "Je suis locataire, est-ce possible ?"),
])
def test_faq_finds_the_answer(question, expected):
    assert rag.search(question)[0][0].question == expected


def test_words_are_normalized():
    assert rag.words("Les Problèmes") == ["probleme"]
    assert rag.words("الثمن والمشكلة") == ["ثمن", "والمشكله"]


def test_every_faq_entry_has_an_answer_and_a_source():
    entries = rag.load()
    assert len(entries) >= 10
    assert all(e.answer and e.source and e.words for e in entries)


# ---------- assistant ----------

def test_customer_space_answers_only_papers_and_steps():
    papers = agent.answer("Comment faire légaliser ma signature ?", settings(), customer())
    assert papers.source == "faq" and not papers.needs_installer
    for question in ("Je suis locataire, est-ce possible ?", UNKNOWN):      # general: to the advisor
        reply = agent.answer(question, settings(), customer())
        assert reply.needs_installer and reply.source == "escalated" and "Sami" in reply.text, question


def test_price_and_complaint_questions_go_to_the_installer():
    for question in ("C'est quoi le prix ?", "9adech el soum ?", "Vous pouvez faire une remise ?",
                     "Je voudrais un devis", "بقداش الكيت ؟", "J'ai un problème avec l'onduleur"):
        reply = agent.answer(question, settings(), customer())
        assert reply.needs_installer and reply.source == "escalated" and "Sami" in reply.text, question


def test_file_question_is_answered_from_the_stage():
    reply = agent.answer("Où en est mon dossier ?", settings(), customer("submitted"), ["Copie de la CIN"])
    assert reply.source == "stage" and not reply.needs_installer
    assert "Déposé à la STEG" in reply.text and "Il vous manque : Copie de la CIN" in reply.text
    assert len(reply.text) < 120                                              # short, no step explanation


def test_date_question_gives_the_stage_and_goes_to_the_installer():
    reply = agent.answer("Quand vient le technicien ?", settings(), customer("file_complete"))
    assert reply.needs_installer and "Sami" in reply.text


# ---------- document check ----------

GOOD = {"document_type": "contract", "readable": True, "complete": True, "signed": True,
        "name_on_document": "Salem Ben Ali", "problems": []}


def test_good_document_still_waits_for_the_installer():
    check = check_document(b"%PDF-1.4", "contract", "MR SALEM BEN ALI", FakeClient(GOOD))
    assert (check.status, check.notes) == ("warning", "Vérification IA : aucun problème vu")


@pytest.mark.parametrize("changes, reason", [
    ({"readable": False}, "illisible"),
    ({"document_type": "steg_bill"}, "facture steg récente"),
    ({"complete": False}, "coupé"),
    ({"signed": False}, "signature absente"),
])
def test_clear_problems_are_refused_with_the_reason(changes, reason):
    check = judge({**GOOD, **changes}, "contract", "MR SALEM BEN ALI")
    assert check.status == "rejected" and reason in check.notes


def test_another_name_is_noted_not_refused():
    check = judge({**GOOD, "name_on_document": "Karim Trabelsi"}, "contract", "MR SALEM BEN ALI")
    assert check.status == "warning" and "Karim Trabelsi" in check.notes


def test_names_are_compared_without_titles_or_accents():
    assert same_person("MR SALEM BEN ALI", "Ben Ali Salem")
    assert same_person("Mme Leïla Trabelsi", "LEILA TRABELSI")
    assert not same_person("MR SALEM BEN ALI", "Mohamed Ben Youssef")      # "ben" alone does not count


def test_customer_name_is_not_in_the_prompt():
    client = FakeClient(GOOD)
    check_document(b"%PDF-1.4", "contract", "MR SALEM BEN ALI", client)
    assert "SALEM" not in client.prompts[0] and "Contrat PROSOL Elec signé" in client.prompts[0]


def test_pdf_is_sent_as_it_is():
    data = b"%PDF-1.4 test"
    assert prepare_attachment(data) == (data, "application/pdf")


def test_signature_not_seen_is_noted_not_refused():
    check = judge({**GOOD, "signed": None}, "contract", "MR SALEM BEN ALI")
    assert check.status == "warning" and "signature à vérifier" in check.notes
