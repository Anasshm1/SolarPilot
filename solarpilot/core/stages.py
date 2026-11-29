"""The stages of a customer, from the first contact to the end of the PROSOL file.

Each stage has a label for the installer, an explanation for the customer, who the next move
depends on, and the WhatsApp message the installer can send when the customer reaches it.
The list is a proposal, to confirm with installers.
"""
from dataclasses import dataclass


@dataclass(frozen=True)
class Stage:
    key: str
    label: str              # shown to the installer and the customer
    customer_text: str      # what is happening, for the customer
    depends_on: str         # "vous" | "installateur" | "STEG" | ""
    whatsapp: str           # message sent to the customer when this stage starts ("" = none)
    customer_label: str = ""  # label shown to the customer when it differs from `label`

    @property
    def label_for_customer(self) -> str:
        return self.customer_label or self.label


STAGES: list[Stage] = [
    Stage("contact", "Contact",
          "Nous avons bien reçu votre demande. Un conseiller vous appelle pour préparer votre étude. "
          "Pour aller plus vite, vous pouvez envoyer votre facture STEG ci-dessous.",
          "installateur", ""),
    Stage("offer_sent", "Devis envoyé",
          "Votre devis est prêt. Prenez le temps de le lire et posez-nous vos questions.",
          "vous", ""),
    Stage("signed", "Signé",
          "Merci pour votre confiance. Nous préparons votre dossier PROSOL. "
          "Envoyez-nous les documents demandés pour aller plus vite.",
          "vous",
          "Bonjour {name}, merci pour votre confiance. Pour préparer votre dossier PROSOL, "
          "envoyez-nous les documents demandés depuis votre espace client : {link}"),
    Stage("file_complete", "Dossier complet",
          "Votre dossier est complet. Nous le vérifions avant de le déposer à la STEG.",
          "installateur",
          "Bonjour {name}, bonne nouvelle : votre dossier est complet. Nous le déposons "
          "très bientôt à la STEG. Suivez-le ici : {link}"),
    Stage("submitted", "Déposé à la STEG",
          "Votre dossier est à la STEG pour étude. Cette attente est normale : "
          "nous suivons votre dossier et vous prévenons dès qu'il avance.",
          "STEG",
          "Bonjour {name}, votre dossier a été déposé à la STEG. L'étude prend un peu de temps, "
          "c'est normal. Nous vous prévenons dès qu'il avance : {link}"),
    Stage("installed", "Installé",
          "Votre installation est en place. Après votre prochaine facture STEG, "
          "envoyez-la ici pour voir vos économies.",
          "",
          "Bonjour {name}, votre installation solaire est terminée. Merci ! Envoyez-nous votre "
          "prochaine facture STEG pour voir vos économies : {link}"),
    Stage("paid", "Payé",
          "Votre projet est terminé. Merci pour votre confiance.",
          "", "", customer_label="Terminé"),
]

LOST = Stage("lost", "Perdu", "Votre projet est en pause. Contactez-nous quand vous voulez.", "", "")

BY_KEY: dict[str, Stage] = {s.key: s for s in [*STAGES, LOST]}
KEYS: list[str] = [s.key for s in STAGES]
LOST_REASONS = ["Trop cher", "Concurrent", "Pas de réponse", "Locataire", "Dossier refusé", "Autre"]

# Stages where the customer must send documents.
DOCUMENT_STAGES = {"signed", "file_complete", "submitted"}
# Stages where the file is over: nothing more to do.
FINISHED = {"paid", "lost"}
# Old stage names (first version of the app) -> new ones.
OLD_KEYS = {"anme_file": "submitted"}
# Old stage labels -> keys (the timeline keeps the words of its time).
OLD_LABELS = {"Offre envoyée": "offer_sent"}

DEPENDS_ON_TEXT = {"vous": "vous", "installateur": "votre installateur", "STEG": "la STEG"}


def get(key: str) -> Stage:
    return BY_KEY[key]


def next_stage(key: str) -> Stage | None:
    """The stage after `key`, or None at the end (and for a lost customer)."""
    if key not in KEYS or key == KEYS[-1]:
        return None
    return STAGES[KEYS.index(key) + 1]


def progress(key: str) -> tuple[int, int]:
    """(position, total) for the customer's progress bar; a lost customer is at 0."""
    if key not in KEYS:
        return 0, len(STAGES)
    return KEYS.index(key) + 1, len(STAGES)


def stage_message(key: str, name: str, link: str) -> str:
    """WhatsApp text for a stage, '' if the stage has none."""
    template = BY_KEY[key].whatsapp
    return template.format(name=name, link=link) if template else ""
