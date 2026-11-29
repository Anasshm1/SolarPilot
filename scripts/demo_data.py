"""Demo data for the presentation: fictional clients at every stage, 2 conversations, specimen documents.

    PYTHONPATH=. .venv/Scripts/python scripts/demo_data.py            add the demo data
    PYTHONPATH=. .venv/Scripts/python scripts/demo_data.py --remove   remove it, and only it

Every demo client has the note "Client de démonstration" and a fake phone number starting with 00:
a WhatsApp link opened by mistake reaches nobody. Documents are generated "SPÉCIMEN" images.
No AI service is called: the assistant's answers come from its rules and its FAQ.
"""
import argparse
import io
from datetime import date, datetime, timedelta
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from solarpilot import reference
from solarpilot.ai import agent
from solarpilot.core.documents import DOC_LABELS, REQUIRED_DOCS
from solarpilot.core.finance import steg_bill_amount
from solarpilot.core.offer import bill_from_amount, build_offers, savings_range
from solarpilot.db import repositories as repo
from solarpilot.db.connection import get_connection
from solarpilot.files import save_upload
from solarpilot.models import BillData, Customer, DocumentCheck, Field, Settings
from solarpilot.output.offer_pdf import build_offer_pdf
from solarpilot.output.whatsapp import space_link

MARK = "Client de démonstration"
DEMO_COMPANY = "Soleil Démo Énergie"
ADVISOR = "Sami"
PATH = ["contact", "offer_sent", "signed", "file_complete", "submitted", "installed", "paid"]

# name, place, target stage, kWh over 2 months, kVA, salesperson, days in the stage
CLIENTS = [
    ("Mouna Gharbi", "Msaken", "contact", None, 0, ADVISOR, 1),
    ("Sonia Ben Ammar", "Sahloul, Sousse", "offer_sent", 560, 6, ADVISOR, 2),
    ("Tarek Zouari", "Monastir", "offer_sent", 380, 4, "", 6),
    ("Walid Hammami", "Hammam Sousse", "signed", 420, 4, ADVISOR, 4),
    ("Leila Saïdi", "Kalâa Kebira", "file_complete", 360, 4, "", 3),
    ("Nabil Chaabane", "Ksar Hellal", "submitted", 480, 6, ADVISOR, 12),
    ("Amel Kéfi", "Skanès, Monastir", "installed", 640, 6, "", 20),
    ("Fathi Ayari", "Mahdia", "paid", 520, 6, ADVISOR, 40),
    ("Karim Trabelsi", "Sahloul, Sousse", "paid", 600, 6, "", 70),
    ("Yassine Masmoudi", "Moknine", "lost", 300, 4, "", 15),
]
# after installation: the bill sent by the customer (share of the devis bill) and their review
AFTER = {
    "Amel Kéfi": (0.22, 5, "Équipe sérieuse, dossier STEG suivi du début à la fin. Ma facture a beaucoup baissé."),
    "Fathi Ayari": (0.30, 5, "Installation propre et rapide. On voyait chaque étape dans l'espace client."),
    "Karim Trabelsi": (0.18, 4, "Très bon suivi. La STEG a mis un peu de temps, mais Sami nous a tenus au courant."),
}
# website contacts: name, place, answers, "TOTAL ÉLECTRICITÉ" over 2 months (DT)
WEBSITE = [
    ("Hédi Mansour", "Sousse", {"owner": "yes", "roof": "yes", "timing": "now"}, 95.0),
    ("Rim Jaziri", "Monastir", {"owner": "yes", "roof": "unknown", "timing": "soon"}, 60.0),
    ("Anis Bouzid", "Sousse", {"owner": "no", "roof": "yes", "timing": "info"}, 40.0),
]


def _font(size: int):
    try:
        return ImageFont.truetype("arial.ttf", size)
    except OSError:
        return ImageFont.load_default(size=size)


def specimen(label: str, name: str) -> bytes:
    """A clearly fake document image."""
    img = Image.new("RGB", (900, 620), "white")
    d = ImageDraw.Draw(img)
    d.rectangle((16, 16, 884, 604), outline=(120, 120, 120), width=4)
    d.text((48, 48), "SPÉCIMEN – document de démonstration", font=_font(34), fill=(190, 30, 30))
    d.text((48, 140), label, font=_font(40), fill=(20, 20, 20))
    d.text((48, 220), f"Nom : {name}", font=_font(30), fill=(60, 60, 60))
    for y in range(300, 520, 44):
        d.line((48, y, 852, y), fill=(200, 200, 200), width=3)
    buffer = io.BytesIO()
    img.save(buffer, "JPEG", quality=85)
    return buffer.getvalue()


def _bill(kwh: float, kva: int, ref: str, place: str) -> BillData:
    end = date.today() - timedelta(days=25)
    amount = round(2 * steg_bill_amount(kwh / 2, reference.tariffs(), kva), 3)
    return BillData(is_steg_bill=True, complete=True, steg_ref=Field(ref), address=Field(place),
                    period_start=Field((end - timedelta(days=61)).isoformat()), period_end=Field(end.isoformat()),
                    months=Field(2), electricity_kwh=Field(kwh), power_kva=Field(kva),
                    amount_to_pay_dt=Field(amount))


def _add_document(conn, c: Customer, doc_type: str, status: str, notes: str, sent_by: str) -> None:
    path = save_upload(c.company_id, c.id, doc_type, f"{doc_type}.jpg", specimen(DOC_LABELS[doc_type], c.name))
    repo.save_document(conn, c.id, DocumentCheck(doc_type, status, notes), str(path), sent_by=sent_by)


def _backdate(conn, customer_id: int, days_in_stage: int) -> None:
    """Spread the history over the past days, so the timeline and the reminders look real."""
    now = datetime.now()
    stage_since = now - timedelta(days=days_in_stage, hours=2)
    rows = [r[0] for r in conn.execute("SELECT id FROM activity WHERE customer_id=? ORDER BY id", (customer_id,))]
    start = stage_since - timedelta(days=2 * max(len(rows) - 1, 1))
    step = (stage_since - start) / max(len(rows) - 1, 1)
    fmt = repo.NOW_FORMAT
    for i, activity_id in enumerate(rows):
        conn.execute("UPDATE activity SET created_at=? WHERE id=?", ((start + step * i).strftime(fmt), activity_id))
    conn.execute("UPDATE customer SET created_at=?, stage_since=?, last_contact_at=? WHERE id=?",
                 (start.strftime(fmt), stage_since.strftime(fmt), stage_since.strftime(fmt), customer_id))
    conn.execute("UPDATE offer SET created_at=? WHERE customer_id=?", (start.strftime(fmt), customer_id))
    conn.execute("UPDATE document SET created_at=? WHERE customer_id=?", (stage_since.strftime(fmt), customer_id))
    conn.commit()


def _ask(conn, c: Customer, settings: Settings, question: str, missing: list[str] | None = None) -> None:
    """A question in the customer space, answered by the real assistant (rules and FAQ only)."""
    reply = agent.answer(question, settings, c, missing)
    repo.add_message(conn, c.id, "customer", question, needs_installer=reply.needs_installer)
    repo.add_message(conn, c.id, "agent", reply.text)


def has_demo(conn) -> bool:
    return conn.execute("SELECT COUNT(*) FROM customer WHERE notes=?", (MARK,)).fetchone()[0] > 0


def create(conn) -> dict[str, Customer]:
    """Add the demo data. Returns the demo clients by name."""
    if has_demo(conn):
        raise SystemExit("Les données de démonstration sont déjà là. Pour recommencer : --remove, puis relancer.")
    s = repo.get_settings(conn)
    if s.company_name == reference.default_settings().company_name:          # never overwrite real settings
        s.company_name, s.advisor_name = DEMO_COMPANY, ADVISOR
        s.site_tagline = "Vos panneaux solaires et votre dossier PROSOL, sans souci"
        s.site_about = ("Nous installons des panneaux solaires chez les familles du Sahel et préparons tout le "
                        "dossier PROSOL Elec avec la STEG. Vous suivez chaque étape depuis votre téléphone.")
        s.site_zone = "Sousse, Monastir, Mahdia, Msaken, Ksar Hellal, Moknine"
        s.site_years = 8
        repo.save_settings(conn, s)
    settings = repo.get_settings(conn)
    made: dict[str, Customer] = {}
    phone = iter(f"00 001 {n:03d}" for n in range(1, 100))

    repo.set_actor("")                                       # website contacts: nobody of the team
    for name, place, answers, total in WEBSITE:
        bill = bill_from_amount(total, 2, before_taxes=True)
        low, high, yearly = savings_range(bill, settings)
        c = repo.create_lead(conn, name, next(phone), answers, yearly, settings.region, address=place)
        c.notes = MARK
        repo.save_customer(conn, c)
        repo.add_note(conn, c.id, f"Estimation vue sur le site : {low} à {high} DT d'économie par mois "
                                  f"({yearly:,.0f} kWh par an)".replace(",", " "))
        _backdate(conn, c.id, 0)
        made[name] = c

    repo.set_actor(ADVISOR)
    for i, (name, place, target, kwh, kva, salesperson, days) in enumerate(CLIENTS, start=1):
        c = Customer(None, name, next(phone), place, f"000{i:06d}", settings.region, status="contact",
                     notes=MARK, source="Visite" if i % 3 else "Recommandation", salesperson=salesperson)
        repo.save_customer(conn, c)
        if kwh:
            bill = _bill(kwh, kva, c.steg_ref, place)
            usage, offers = build_offers(bill, settings)
            pdf = build_offer_pdf(c, usage, offers, settings, len(offers) - 1)
            repo.save_offer(conn, c.id, bill, usage, offers[-1], str(pdf), published=True)
        steps = PATH[1:PATH.index(target) + 1] if target in PATH else ["offer_sent", "lost"]
        for stage in steps:
            if stage == "file_complete":                     # the 5 official documents, all valid
                for doc in REQUIRED_DOCS:
                    _add_document(conn, c, doc, "ok", "vérifié par l'installateur",
                                  "installer" if doc == "connection_request" else "customer")
                _add_document(conn, c, "steg_bill", "ok", "vérifié par l'installateur", "customer")
            repo.update_status(conn, c.id, stage, lost_reason="Prix trop élevé" if stage == "lost" else None)
        if name in AFTER and kwh:
            share, stars, text = AFTER[name]
            repo.save_bill_after(conn, c.id, round(bill.amount_to_pay_dt.value * share))
            repo.save_review(conn, c.id, stars, text)
            repo.set_review_status(conn, repo.get_review(conn, c.id)["id"], "shown")
        if target == "signed":                               # papers on the way: one to check, one refused
            _add_document(conn, c, "cin", "warning", "à vérifier", "customer")
            _add_document(conn, c, "contract", "rejected", "Vérification IA : signature absente", "customer")
        _backdate(conn, c.id, days)
        made[name] = repo.get_customer(conn, c.id)

    repo.set_next_action(conn, made["Mouna Gharbi"].id, "Visiter le toit", date.today())
    repo.set_next_action(conn, made["Nabil Chaabane"].id, "Appeler la STEG pour le dossier",
                         date.today() + timedelta(days=2))

    # Conversation 1: a price question, waiting for the team.
    _ask(conn, made["Sonia Ben Ammar"], settings,
         "Bonjour, avec la subvention je paie combien au final ? On peut payer en plusieurs fois ?")
    # Conversation 2: a date question answered by the team, then a question the FAQ answers.
    walid = made["Walid Hammami"]
    _ask(conn, walid, settings, "wa9tech yjiw yrakbou el panneaux ?", ["Contrat PROSOL Elec signé"])
    repo.add_message(conn, walid.id, "installer",
                     "Bonjour Walid. Dès que votre dossier est complet, nous le déposons à la STEG. Après son "
                     "accord, nous installons dans les 30 jours ouvrables.")
    _ask(conn, walid, settings, "Comment faire légaliser ma signature ?")
    repo.set_actor("")
    return made


def remove(conn) -> int:
    """Remove the demo clients, their history, documents and files. Returns the number of clients."""
    ids = [r[0] for r in conn.execute("SELECT id FROM customer WHERE notes=?", (MARK,))]
    if ids:
        marks = ",".join("?" * len(ids))
        files = [r[0] for r in conn.execute(f"SELECT file_path FROM document WHERE customer_id IN ({marks})", ids)]
        files += [r[0] for r in conn.execute(f"SELECT pdf_path FROM offer WHERE customer_id IN ({marks})", ids)]
        for table in ("activity", "message", "document", "offer", "problem", "review"):
            conn.execute(f"DELETE FROM {table} WHERE customer_id IN ({marks})", ids)
        conn.execute(f"DELETE FROM customer WHERE id IN ({marks})", ids)
        conn.commit()
        for f in files:
            if f:
                Path(f).unlink(missing_ok=True)
    s = repo.get_settings(conn)
    if s.company_name == DEMO_COMPANY:                       # back to the default texts
        d = reference.default_settings()
        s.company_name, s.advisor_name = d.company_name, d.advisor_name
        s.site_tagline, s.site_about, s.site_zone = d.site_tagline, d.site_about, d.site_zone
        s.site_years = d.site_years
        repo.save_settings(conn, s)
    return len(ids)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--remove", action="store_true", help="remove the demo data")
    conn = get_connection()
    if parser.parse_args().remove:
        print(f"{remove(conn)} clients de démonstration supprimés.")
        return
    made = create(conn)
    print(f"{len(made)} clients de démonstration ajoutés.")
    print("Aujourd'hui :")
    for c, reason in repo.today_tasks(conn):
        print(f"  - {c.name} : {reason}")
    print(f"Espace client de Walid Hammami : {space_link(made['Walid Hammami'])}")


if __name__ == "__main__":
    main()
