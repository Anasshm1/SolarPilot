"""Files uploaded for a customer (documents of the PROSOL file), the whole file as a ZIP,
and deletion of old data.

Stored under storage/uploads/<company>/<customer>/, never published. File names do not contain
the customer's name.
"""
import io
import zipfile
from datetime import datetime
from pathlib import Path

from PIL import Image, ImageFilter, ImageStat

from solarpilot import config
from solarpilot.core import documents
from solarpilot.formatting import format_dt_round
from solarpilot.models import Customer, Settings

ALLOWED = {".jpg", ".jpeg", ".png", ".webp", ".pdf"}
MAX_BYTES = 10 * 1024 * 1024
MAX_360_BYTES = 25 * 1024 * 1024        # 360° photos are big
MIN_SIDE = 400                          # px: smaller photos are not readable
# shortcut: calibrated on 8 bill photos (sharp 1100-4300, blurred 2-17); adjust with real refused photos.
BLUR_LIMIT = 20

# File names in the ZIP, numbered in the order of the STEG list, then the extra documents.
ZIP_NAMES = {"connection_request": "Demande_raccordement_FM0", "cin": "CIN", "contract": "Contrat_PROSOL",
             "adhesion_form": "Adhesion_credit_FM2", "consumption_form": "Historique_consommation_FM1",
             "steg_bill": "Facture_STEG", "photos": "Photos_toit"}


def is_image(data: bytes) -> bool:
    try:
        with Image.open(io.BytesIO(data)) as image:
            image.verify()
        return True
    except Exception:
        return False


def _readable(suffix: str, data: bytes) -> bool:
    """The content must match the extension: a real PDF or a real image."""
    if suffix == ".pdf":
        return data[:5] == b"%PDF-"
    return is_image(data)


def photo_problem(data: bytes, filename: str, check_blur: bool = True) -> str | None:
    """Quick check on the PC, without AI (the photo never leaves the PC): too small or blurry.
    Returns the message for the customer, or None. PDFs are not checked."""
    if Path(filename).suffix.lower() == ".pdf" or not is_image(data):
        return None                                  # save_upload refuses unreadable files
    with Image.open(io.BytesIO(data)) as image:
        if min(image.size) < MIN_SIDE:
            return "Photo trop petite : prenez le papier en entier, de plus près."
        if not check_blur:
            return None
        gray = image.convert("L")
        gray.thumbnail((1000, 1000))
        edges = gray.filter(ImageFilter.FIND_EDGES).crop((4, 4, gray.width - 4, gray.height - 4))
        if ImageStat.Stat(edges).var[0] < BLUR_LIMIT:
            return "Photo floue : posez le papier à plat, avec de la lumière, et reprenez la photo."
    return None


def is_360(data: bytes) -> bool:
    """A 360° photo (equirectangular) is twice as wide as it is tall."""
    try:
        with Image.open(io.BytesIO(data)) as image:
            return 1.9 <= image.width / image.height <= 2.1
    except Exception:
        return False


def save_upload(company_id: int, customer_id: int, doc_type: str, filename: str, data: bytes,
                max_bytes: int = MAX_BYTES) -> Path:
    suffix = Path(filename).suffix.lower()
    if suffix not in ALLOWED:
        raise ValueError("Format non accepté. Envoyez une photo (JPG, PNG) ou un PDF.")
    if len(data) > max_bytes:
        raise ValueError(f"Fichier trop lourd ({max_bytes // (1024 * 1024)} Mo maximum).")
    if not _readable(suffix, data):
        raise ValueError("Fichier illisible. Envoyez une photo nette ou un PDF.")
    folder = config.UPLOADS_DIR / str(company_id) / str(customer_id)
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{doc_type}_{datetime.now():%Y%m%d_%H%M%S_%f}{suffix}"
    path.write_bytes(data)
    return path


def zip_name(customer: Customer) -> str:
    from solarpilot.db.repositories import slugify
    return f"dossier_PROSOL_{slugify(customer.name)}.zip"


def file_zip(conn, customer: Customer, settings: Settings) -> bytes:
    """The whole PROSOL file in one ZIP, ready to send or print: the validated documents
    (01_CIN.jpg, 02_Facture_STEG.pdf...), the offer PDF and a summary sheet.
    Refused, unchecked and deleted files are left out."""
    from solarpilot.db import repositories as repo
    docs = repo.list_documents(conn, customer.id)
    lines = [f"Dossier PROSOL - {customer.name}",
             f"Préparé par {settings.company_name} le {datetime.now():%d/%m/%Y}", "",
             f"Nom : {customer.name}", f"Téléphone : {customer.phone or '-'}",
             f"Adresse : {customer.address or '-'}", f"Référence STEG : {customer.steg_ref or '-'}",
             f"Gouvernorat : {customer.region or '-'}", "", "Documents :"]
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as z:
        for number, doc in enumerate(documents.ALL_DOCS, start=1):
            paths = [Path(d["file_path"]) for d in docs
                     if d["type"] == doc and d["check_status"] == "ok" and d["file_path"]
                     and Path(d["file_path"]).exists()]
            names = []
            for i, path in enumerate(paths, start=1):
                names.append(f"{number:02d}_{ZIP_NAMES[doc]}" + (f"_{i}" if len(paths) > 1 else "")
                             + path.suffix)
                z.write(path, names[-1])
            missing = "manquant" if doc in documents.REQUIRED_DOCS else "-"
            lines.append(f"  [{'x' if names else ' '}] {documents.label(doc)} : "
                         + (", ".join(names) if names else missing))
        offer = repo.latest_offer(conn, customer.id)
        if offer and offer["pdf_path"] and Path(offer["pdf_path"]).exists():
            z.write(offer["pdf_path"], f"{len(documents.ALL_DOCS) + 1:02d}_Devis.pdf")
            lines += ["", f"Installation : {offer['panels']} panneaux, {offer['kwp']:.2f} kWc".replace(".", ","),
                      f"Prix : {format_dt_round(offer['price'])}, "
                      f"subvention PROSOL estimée : {format_dt_round(offer['subsidy'])}"]
        z.writestr("00_Recapitulatif.txt", "﻿" + "\r\n".join(lines) + "\r\n")   # BOM: accents in Notepad
    return buffer.getvalue()


def purge_old_data(conn, older_than_days: int) -> int:
    """Delete documents of finished files and old saved AI answers (they can contain names).
    Returns the number of files deleted."""
    from solarpilot.db import repositories as repo
    from solarpilot.llm import cache
    return repo.purge_finished_documents(conn, older_than_days) + cache.purge(older_than_days)
