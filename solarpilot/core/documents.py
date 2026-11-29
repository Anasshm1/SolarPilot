"""Documents of the PROSOL file.

The required list is the file the installer deposits at the STEG district, in its official order
(PROSOL Elec Économique). For the classic PROSOL Elec, the list is still to confirm.
"""

# Official file, in the order of the STEG list.
REQUIRED_DOCS: list[str] = ["connection_request", "cin", "contract", "adhesion_form", "consumption_form"]
# Useful to the installer but not asked by the STEG: kept in the file, not counted.
EXTRA_DOCS: list[str] = ["steg_bill", "photos"]
ALL_DOCS: list[str] = REQUIRED_DOCS + EXTRA_DOCS

DOC_LABELS = {
    "connection_request": "Demande de raccordement (FM0)",
    "cin": "Copie de la CIN",
    "contract": "Contrat PROSOL Elec signé",
    "adhesion_form": "Formulaire d'adhésion et de crédit (FM2)",
    "consumption_form": "Demande d'historique de consommation (FM1)",
    "steg_bill": "Facture STEG récente",
    "photos": "Photos du toit",
    "roof_360": "Toit en 360°",
    "roof_front": "Toit : côté devant",
    "roof_back": "Toit : côté derrière",
    "roof_left": "Toit : côté gauche",
    "roof_right": "Toit : côté droit",
}

# Roof sent by the customer from their space (optional, not part of the STEG file).
ROOF_360 = "roof_360"
ROOF_SIDES = ["roof_front", "roof_back", "roof_left", "roof_right"]

# What the customer must do for each document they send (shown in their space).
CUSTOMER_HELP = {
    "cin": "Photo nette des deux faces de votre carte d'identité.",
    "contract": "Signez le contrat remis par votre installateur et faites légaliser votre signature "
                "à la municipalité.",
    "adhesion_form": "Signez le formulaire d'adhésion et de crédit et faites légaliser votre signature.",
    "consumption_form": "Signez la demande d'historique de consommation préparée par votre installateur.",
}

# Documents the customer sends from their space; the others are prepared by the installer.
CUSTOMER_DOCS = ["cin", "contract", "adhesion_form", "consumption_form"]

# Status of a document: checked and valid, waiting for a check, refused (to send again), not received.
STATUS_TEXT = {"ok": "validé", "warning": "à vérifier", "rejected": "refusé", "missing": "manquant"}

# Where the list comes from (same format as the checks in data/prosol.json).
CHECKS = [
    {
        "rule": "Dossier de raccordement : demande de raccordement (FM0), copie de la CIN, contrat PROSOL "
                "Elec Économique signé (signature légalisée), formulaire d'adhésion et de crédit FM2 "
                "(signature légalisée), demande d'historique de consommation FM1",
        "status": "vérifié",
        "source": "STEG, Manuel des procédures PROSOL ELEC Économique (01/10/2025), §9",
        "url": "https://www.steg.com.tn/system/files/pdf/Manuel_des_procedures_homologation_kit%20_PV.pdf",
        "checked_on": "2026-11-26",
    },
    {
        "rule": "Même liste pour le PROSOL Elec classique (systèmes plus grands que le kit Économique)",
        "status": "à confirmer",
        "source": "Aucun texte trouvé : à demander aux installateurs",
        "url": "",
        "checked_on": "2026-11-26",
    },
]


def label(doc_type: str) -> str:
    return DOC_LABELS.get(doc_type, doc_type)
