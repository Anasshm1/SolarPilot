"""Read and write functions per table. Every function takes the connection first.

- Every record belongs to a company (`company_id`): one database serves all installers.
- Every change to a customer also writes a line in its timeline (table `activity`), with the name
  of the team member who did it (`set_actor`, called by the CRM login on every screen).
- Screens never write SQL: they call these functions.
"""
import json
import re
import secrets
import sqlite3
import unicodedata
from contextvars import ContextVar
from dataclasses import asdict
from datetime import date, datetime, timedelta
from pathlib import Path

from solarpilot import reference, security
from solarpilot.config import DEFAULT_COMPANY_ID as CO
from solarpilot.core import documents, leads, stages
from solarpilot.models import (BillData, Customer, DocumentCheck, Member, MonthlyUsage, OfferResult,
                               Settings)

NOW_FORMAT = "%Y-%m-%d %H:%M:%S"


def _now() -> str:
    return datetime.now().strftime(NOW_FORMAT)


def _datetime(value: str | None) -> datetime | None:
    return datetime.strptime(value, NOW_FORMAT) if value else None


def _date(value: str | None) -> date | None:
    return date.fromisoformat(value) if value else None


def _customer(row: sqlite3.Row) -> Customer:
    return Customer(
        id=row["id"], name=row["name"], phone=row["phone"] or "", address=row["address"] or "",
        steg_ref=row["steg_ref"] or "", region=row["region"] or "", status=row["status"],
        lost_reason=row["lost_reason"], notes=row["notes"] or "",
        last_contact_at=_datetime(row["last_contact_at"]), created_at=_datetime(row["created_at"]),
        token=row["token"] or "", salesperson=row["salesperson"] or "", source=row["source"] or "",
        temperature=row["temperature"] or "", temperature_reason=row["temperature_reason"] or "",
        lead_answers=json.loads(row["lead_answers_json"] or "{}"),
        next_action=row["next_action"] or "", next_action_date=_date(row["next_action_date"]),
        stage_since=_datetime(row["stage_since"]), company_id=row["company_id"])


# ---------- timeline ----------

# Team member using the CRM in this run (each Streamlit run has its own thread, so its own value).
_actor: ContextVar[str] = ContextVar("actor", default="")


def set_actor(name: str) -> None:
    """Who does the next actions: written next to each line of the timeline ('' = nobody)."""
    _actor.set(name)


def add_activity(conn: sqlite3.Connection, customer_id: int, kind: str, text: str,
                 stage: str | None = None) -> None:
    """The company comes from the customer, so callers never pass it. `stage`: the stage key
    of a stage change (the dashboard counts with it, never with the text)."""
    conn.execute("INSERT INTO activity (company_id, customer_id, kind, text, actor, created_at, stage)"
                 " SELECT company_id, id, ?, ?, ?, ?, ? FROM customer WHERE id=?",
                 (kind, text, _actor.get(), _now(), stage, customer_id))
    conn.commit()


def timeline(conn: sqlite3.Connection, customer_id: int) -> list[sqlite3.Row]:
    """Newest first."""
    return conn.execute("SELECT * FROM activity WHERE customer_id=? ORDER BY id DESC",
                        (customer_id,)).fetchall()


def add_note(conn: sqlite3.Connection, customer_id: int, text: str) -> None:
    add_activity(conn, customer_id, "note", text)


# ---------- customers ----------

_COLUMNS = ("name", "phone", "address", "steg_ref", "region", "status", "lost_reason", "notes",
            "salesperson", "source", "temperature", "temperature_reason", "lead_answers_json",
            "next_action", "next_action_date")


def _values(c: Customer) -> tuple:
    return (c.name, c.phone, c.address, c.steg_ref, c.region, c.status, c.lost_reason, c.notes,
            c.salesperson, c.source, c.temperature, c.temperature_reason,
            json.dumps(c.lead_answers, ensure_ascii=False), c.next_action,
            c.next_action_date.isoformat() if c.next_action_date else None)


def save_customer(conn: sqlite3.Connection, c: Customer) -> int:
    """Create (id None) or update a customer. A new customer gets its private space link."""
    if c.status not in stages.BY_KEY:
        raise ValueError(f"unknown stage: {c.status}")
    if c.id is None:
        c.token = c.token or secrets.token_urlsafe(16)
        now = _now()
        cols = ", ".join(_COLUMNS)
        marks = ", ".join("?" * len(_COLUMNS))
        cur = conn.execute(
            f"INSERT INTO customer (company_id, {cols}, token, last_contact_at, created_at, stage_since)"
            f" VALUES (?, {marks}, ?, ?, ?, ?)", (c.company_id, *_values(c), c.token, now, now, now))
        c.id = cur.lastrowid
        conn.commit()
        add_activity(conn, c.id, "created", "Client créé" + (f" (source : {c.source})" if c.source else ""))
    else:
        sets = ", ".join(f"{col}=?" for col in _COLUMNS)
        conn.execute(f"UPDATE customer SET {sets} WHERE id=? AND company_id=?",
                     (*_values(c), c.id, c.company_id))
        conn.commit()
    return c.id


def _digits(phone: str) -> str:
    return "".join(ch for ch in phone or "" if ch.isdigit())[-8:]


def find_customer(conn: sqlite3.Connection, phone: str = "", steg_ref: str = "", name: str = "",
                  company_id: int = CO) -> Customer | None:
    """The same person already in the CRM: same phone, or same STEG reference (same bill).
    The name alone is used only when neither phone nor reference is given (homonyms are rare here)."""
    digits, ref = _digits(phone), (steg_ref or "").strip()
    known = list_customers(conn, company_id=company_id)
    for c in known:
        if (digits and _digits(c.phone) == digits) or (ref and (c.steg_ref or "").strip() == ref):
            return c
    key = " ".join((name or "").split()).casefold()
    if not digits and not ref and key:
        return next((c for c in known if " ".join(c.name.split()).casefold() == key), None)
    return None


def create_lead(conn: sqlite3.Connection, name: str, phone: str, answers: dict, yearly_kwh: float | None,
                region: str, company_id: int = CO, steg_ref: str = "", address: str = "",
                source: str = "Site web") -> Customer:
    """New contact from the website (or recommended by a customer), sorted hot / warm / cold by rules (no AI).
    A person already known (phone or STEG reference) gets a timeline line instead of a duplicate."""
    if (_digits(phone) or steg_ref) and (known := find_customer(conn, phone, steg_ref, company_id=company_id)):
        add_activity(conn, known.id, "info", "Nouvelle demande sur le site web" if source == "Site web"
                     else f"Nouvelle demande ({source.lower()})")
        return known
    temperature, reason = leads.score_lead(answers, yearly_kwh)
    c = Customer(id=None, name=" ".join(name.split()), phone=phone, address=address, steg_ref=steg_ref,
                 region=region, status="contact", source=source, temperature=temperature,
                 temperature_reason=reason, company_id=company_id,
                 lead_answers={**answers, "yearly_kwh": round(yearly_kwh) if yearly_kwh else None})
    save_customer(conn, c)
    return c


def get_customer(conn: sqlite3.Connection, id: int, company_id: int = CO) -> Customer:
    """Only within the company: an installer never opens another company's customer."""
    row = conn.execute("SELECT * FROM customer WHERE id=? AND company_id=?", (id, company_id)).fetchone()
    if row is None:
        raise KeyError(f"customer {id} not found")
    return _customer(row)


def get_customer_by_token(conn: sqlite3.Connection, token: str) -> Customer | None:
    """Customer space access. An empty or unknown token gives None."""
    if not token or len(token) < 16:
        return None
    row = conn.execute("SELECT * FROM customer WHERE token=?", (token,)).fetchone()
    return _customer(row) if row else None


def list_customers(conn: sqlite3.Connection, status: str | None = None, search: str = "",
                   salesperson: str = "", company_id: int = CO) -> list[Customer]:
    sql, args = "SELECT * FROM customer WHERE company_id=?", [company_id]
    if status:
        sql += " AND status=?"
        args.append(status)
    if salesperson:
        sql += " AND salesperson=?"
        args.append(salesperson)
    if search:
        sql += " AND (name LIKE ? OR phone LIKE ? OR steg_ref LIKE ? OR address LIKE ?)"
        args += [f"%{search}%"] * 4
    sql += " ORDER BY last_contact_at DESC"
    return [_customer(r) for r in conn.execute(sql, args)]


def customers_to_follow_up(conn: sqlite3.Connection, days: int = 3,
                           company_id: int = CO) -> list[Customer]:
    """Offer sent at least `days` days ago and no news since."""
    limit = (datetime.now() - timedelta(days=days)).strftime(NOW_FORMAT)
    rows = conn.execute("SELECT * FROM customer WHERE company_id=? AND status='offer_sent'"
                        " AND last_contact_at<=? ORDER BY last_contact_at", (company_id, limit))
    return [_customer(r) for r in rows]


def update_status(conn: sqlite3.Connection, id: int, status: str,
                  lost_reason: str | None = None) -> None:
    if status not in stages.BY_KEY:
        raise ValueError(f"unknown stage: {status}")
    now = _now()
    conn.execute("UPDATE customer SET status=?, lost_reason=?, last_contact_at=?, stage_since=? WHERE id=?",
                 (status, lost_reason if status == "lost" else None, now, now, id))
    conn.commit()
    text = f"Étape : {stages.get(status).label}"
    if status == "lost" and lost_reason:
        text += f" ({lost_reason})"
    add_activity(conn, id, "stage", text, stage=status)


def touch(conn: sqlite3.Connection, id: int, text: str = "Client relancé") -> None:
    """Record a contact (follow-up sent) today."""
    conn.execute("UPDATE customer SET last_contact_at=? WHERE id=?", (_now(), id))
    conn.commit()
    add_activity(conn, id, "followup", text)


def set_next_action(conn: sqlite3.Connection, id: int, text: str, when: date | None) -> None:
    conn.execute("UPDATE customer SET next_action=?, next_action_date=? WHERE id=?",
                 (text, when.isoformat() if when and text else None, id))
    conn.commit()
    if text:
        add_activity(conn, id, "next_action",
                     f"Prochaine action : {text}" + (f" le {when:%d/%m/%Y}" if when else ""))


def complete_next_action(conn: sqlite3.Connection, id: int) -> None:
    row = conn.execute("SELECT next_action FROM customer WHERE id=?", (id,)).fetchone()
    if row and row["next_action"]:
        add_activity(conn, id, "next_action", f"Fait : {row['next_action']}")
    conn.execute("UPDATE customer SET next_action='', next_action_date=NULL, last_contact_at=? WHERE id=?",
                 (_now(), id))
    conn.commit()


def today_tasks(conn: sqlite3.Connection, follow_up_days: int = 3, today: date | None = None,
                company_id: int = CO) -> list[tuple[Customer, str]]:
    """What the installer should do today, most urgent first: (customer, reason)."""
    today = today or date.today()
    tasks: list[tuple[Customer, str]] = []
    seen: set[int] = set()

    def add(c: Customer, reason: str) -> None:
        if c.id not in seen:
            seen.add(c.id)
            tasks.append((c, reason))

    for c in customers_waiting_answer(conn, company_id):
        add(c, "Question du client en attente")
    for row in conn.execute("SELECT c.*, p.kind AS problem_kind FROM problem p JOIN customer c ON c.id=p.customer_id"
                            " WHERE p.company_id=? AND p.solved_at IS NULL ORDER BY p.id", (company_id,)):
        add(_customer(row), f"Problème signalé : {row['problem_kind']}")
    for row in conn.execute("SELECT c.* FROM review r JOIN customer c ON c.id=r.customer_id"
                            " WHERE r.company_id=? AND r.status='new' ORDER BY r.id", (company_id,)):
        add(_customer(row), "Avis client à publier")
    # "never contacted": no call ("Appel fait") and no reminder recorded yet
    never = (" AND next_action='' AND NOT EXISTS (SELECT 1 FROM activity a WHERE a.customer_id=customer.id"
             " AND a.kind IN ('followup', 'next_action'))")
    for row in conn.execute("SELECT * FROM customer WHERE company_id=? AND status='contact'"
                            " AND temperature='hot'" + never + " ORDER BY created_at", (company_id,)):
        add(_customer(row), "Nouveau contact chaud : appeler")
    for row in conn.execute("SELECT * FROM customer WHERE company_id=? AND next_action_date IS NOT NULL"
                            " AND next_action_date<=? AND status NOT IN ('paid','lost')"
                            " ORDER BY next_action_date", (company_id, today.isoformat())):
        c = _customer(row)
        add(c, c.next_action + (" (en retard)" if c.next_action_date < today else ""))
    for row in conn.execute("SELECT * FROM customer WHERE company_id=? AND status='contact'"
                            + never + " ORDER BY created_at", (company_id,)):
        add(_customer(row), "Nouveau contact : appeler")
    for c in customers_to_follow_up(conn, follow_up_days, company_id):
        add(c, "Relancer : devis sans réponse")
    return tasks


# ---------- offers ----------

def save_offer(conn: sqlite3.Connection, customer_id: int, bill: BillData, usage: MonthlyUsage,
               result: OfferResult, pdf_path: str, published: bool = False) -> int:
    """A new devis. It reaches the customer space only once the installer publishes it."""
    o = result.option
    cur = conn.execute(
        "INSERT INTO offer (company_id, customer_id, bill_json, usage_json, kwp, panels, price,"
        " subsidy, savings, payback, pdf_path, created_at, published)"
        " SELECT company_id, id, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ? FROM customer WHERE id=?",
        (json.dumps(asdict(bill), ensure_ascii=False), json.dumps(usage.kwh), o.kwp, o.panels,
         result.price_dt, result.subsidy_dt, result.monthly_savings_dt, result.payback_years,
         pdf_path, _now(), int(published), customer_id))
    conn.commit()
    add_activity(conn, customer_id, "offer",
                 f"Devis : {o.panels} panneaux, {o.kwp:.2f} kWc".replace(".", ","))
    return cur.lastrowid


def save_bill_after(conn: sqlite3.Connection, customer_id: int, amount_dt: float) -> None:
    """The customer's STEG bill after installation, to compare with the bill of the devis."""
    conn.execute("UPDATE customer SET bill_after_dt=? WHERE id=?", (amount_dt, customer_id))
    conn.commit()
    add_activity(conn, customer_id, "info", f"Facture après installation : {amount_dt:.0f} DT")


def bill_after(conn: sqlite3.Connection, customer_id: int) -> float | None:
    row = conn.execute("SELECT bill_after_dt FROM customer WHERE id=?", (customer_id,)).fetchone()
    return row["bill_after_dt"] if row else None


def latest_offer(conn: sqlite3.Connection, customer_id: int, published_only: bool = False) -> sqlite3.Row | None:
    return conn.execute("SELECT * FROM offer WHERE customer_id=?" + (" AND published=1" if published_only else "")
                        + " ORDER BY id DESC LIMIT 1", (customer_id,)).fetchone()


def publish_offer(conn: sqlite3.Connection, offer_id: int, company_id: int = CO) -> None:
    """Show the devis in the customer space ("Mon étude"). Closes the "Étude à préparer" task."""
    row = conn.execute("SELECT customer_id FROM offer WHERE id=? AND company_id=?", (offer_id, company_id)).fetchone()
    if row is None:
        raise KeyError(f"offer {offer_id} not found")
    conn.execute("UPDATE offer SET published=1 WHERE id=?", (offer_id,))
    conn.commit()
    add_activity(conn, row["customer_id"], "info", "Étude publiée dans l'espace client")
    c = get_customer(conn, row["customer_id"], company_id)
    if c.next_action.startswith("Étude à préparer"):
        complete_next_action(conn, c.id)


# ---------- reviews: customer space -> website, once the installer publishes them ----------

REVIEW_STATUS = {"new": "À publier", "shown": "Publié sur le site", "hidden": "Pas publié"}
CIVILITIES = {"m", "m.", "mr", "mme", "mlle", "mr.", "mme."}


def save_review(conn: sqlite3.Connection, customer_id: int, stars: int, text: str) -> None:
    """One review per customer. A changed review waits again for the installer."""
    if not 1 <= stars <= 5:
        raise ValueError("stars: 1 to 5")
    conn.execute("INSERT INTO review (company_id, customer_id, stars, text, created_at)"
                 " SELECT company_id, id, ?, ?, ? FROM customer WHERE id=?"
                 " ON CONFLICT(customer_id) DO UPDATE SET stars=excluded.stars, text=excluded.text,"
                 " created_at=excluded.created_at, status='new'", (stars, text, _now(), customer_id))
    conn.commit()
    add_activity(conn, customer_id, "info", f"Avis laissé : {stars}/5" + (f" · {text}" if text else ""))


def get_review(conn: sqlite3.Connection, customer_id: int) -> sqlite3.Row | None:
    return conn.execute("SELECT * FROM review WHERE customer_id=?", (customer_id,)).fetchone()


def set_review_status(conn: sqlite3.Connection, review_id: int, status: str, company_id: int = CO) -> None:
    if status not in ("shown", "hidden"):
        raise ValueError(f"unknown review status: {status}")
    row = conn.execute("SELECT customer_id FROM review WHERE id=? AND company_id=?", (review_id, company_id)).fetchone()
    if row is None:
        raise KeyError(f"review {review_id} not found")
    conn.execute("UPDATE review SET status=? WHERE id=?", (status, review_id))
    conn.commit()
    add_activity(conn, row["customer_id"], "info",
                 "Avis publié sur le site" if status == "shown" else "Avis pas publié sur le site")


def _governorate(address: str) -> str:
    """The governorate named last in the address ('... 4023 SOUSSE' -> 'Sousse'), '' if none: never a street."""
    text, best, end = f"-{slugify(address)}-", "", -1
    for region in reference.solar()["regions"]:
        key = f"-{slugify(region)}-"
        if (at := text.rfind(key)) >= 0 and at + len(key) > end:
            best, end = region, at + len(key)
    return best


def public_name(name: str, address: str) -> str:
    """How a customer signs a review on the website: 'Amel K. · Sousse' (no full name, no street)."""
    words = [w for w in name.split() if w.casefold() not in CIVILITIES] or ["Client"]
    signature = words[0].capitalize() + (f" {words[-1][0].upper()}." if len(words) > 1 else "")
    place = _governorate(address)
    return f"{signature} · {place}" if place else signature


def public_reviews(conn: sqlite3.Connection, company_id: int = CO, limit: int = 6) -> list[dict]:
    rows = conn.execute("SELECT r.stars, r.text, c.name, c.address FROM review r JOIN customer c ON c.id=r.customer_id"
                        " WHERE r.company_id=? AND r.status='shown' ORDER BY r.id DESC LIMIT ?", (company_id, limit))
    return [{"stars": r["stars"], "text": r["text"], "author": public_name(r["name"], r["address"] or "")}
            for r in rows]


MIN_CLIENTS_FOR_AVERAGE = 3     # below this, the website shows no average (too few real bills)


def site_numbers(conn: sqlite3.Connection, company_id: int = CO) -> dict:
    """Numbers for the website, from real files only: installations done, and the average saving per month
    measured on the bills customers sent after installation (None below MIN_CLIENTS_FOR_AVERAGE)."""
    done = "company_id=? AND status IN ('installed', 'paid')"
    installations = conn.execute(f"SELECT COUNT(*) FROM customer WHERE {done}", (company_id,)).fetchone()[0]
    savings = []
    for row in conn.execute("SELECT bill_after_dt, (SELECT bill_json FROM offer o WHERE o.customer_id=customer.id"
                            " ORDER BY o.id DESC LIMIT 1) AS bill_json FROM customer"
                            f" WHERE {done} AND bill_after_dt IS NOT NULL", (company_id,)):
        bill = json.loads(row["bill_json"] or "{}")
        try:
            before = float((bill.get("amount_to_pay_dt") or {}).get("value"))
            months = float((bill.get("months") or {}).get("value") or 2)
        except (TypeError, ValueError):
            continue
        # shortcut: compares as if the bill after covered the same months as the devis bill; store its months to upgrade.
        if before > 0 and months > 0:
            savings.append((before - row["bill_after_dt"]) / months)
    average = round(sum(savings) / len(savings)) if len(savings) >= MIN_CLIENTS_FOR_AVERAGE else None
    return {"installations": installations, "average_saving_dt": average, "measured_clients": len(savings)}


# ---------- problems reported after installation ----------

def add_problem(conn: sqlite3.Connection, customer_id: int, kind: str, text: str, photo_path: str | None) -> None:
    conn.execute("INSERT INTO problem (company_id, customer_id, kind, text, photo_path, created_at)"
                 " SELECT company_id, id, ?, ?, ?, ? FROM customer WHERE id=?",
                 (kind, text, photo_path, _now(), customer_id))
    conn.commit()
    add_activity(conn, customer_id, "info", f"Problème signalé : {kind}" + (f" · {text}" if text else ""))


def list_problems(conn: sqlite3.Connection, customer_id: int) -> list[sqlite3.Row]:
    return conn.execute("SELECT * FROM problem WHERE customer_id=? ORDER BY id DESC", (customer_id,)).fetchall()


def solve_problem(conn: sqlite3.Connection, problem_id: int, company_id: int = CO) -> None:
    row = conn.execute("SELECT customer_id, kind FROM problem WHERE id=? AND company_id=?",
                       (problem_id, company_id)).fetchone()
    if row is None:
        raise KeyError(f"problem {problem_id} not found")
    conn.execute("UPDATE problem SET solved_at=? WHERE id=?", (_now(), problem_id))
    conn.commit()
    add_activity(conn, row["customer_id"], "info", f"Problème réglé : {row['kind']}")


# ---------- documents ----------

def save_document(conn: sqlite3.Connection, customer_id: int, check: DocumentCheck,
                  file_path: str, sent_by: str = "installer", detected_type: str | None = None) -> int:
    cur = conn.execute(
        "INSERT INTO document (company_id, customer_id, type, file_path, check_status, check_notes,"
        " detected_type, sent_by, created_at)"
        " SELECT company_id, id, ?, ?, ?, ?, ?, ?, ? FROM customer WHERE id=?",
        (check.doc_type, file_path, check.status, check.notes, detected_type or check.doc_type,
         sent_by, _now(), customer_id))
    conn.commit()
    who = "par le client" if sent_by == "customer" else "par l'installateur"
    detail = check.notes if check.notes.startswith("Vérification IA") else \
        documents.STATUS_TEXT.get(check.status, check.status)
    add_activity(conn, customer_id, "document",
                 f"Document reçu {who} : {documents.label(check.doc_type)} ({detail})")
    return cur.lastrowid


def review_document(conn: sqlite3.Connection, document_id: int, ok: bool, company_id: int = CO) -> None:
    """The installer validates or refuses a document. A refused one is asked again to the customer."""
    row = conn.execute("SELECT customer_id, type FROM document WHERE id=? AND company_id=?",
                       (document_id, company_id)).fetchone()
    if row is None:
        raise KeyError(f"document {document_id} not found")
    conn.execute("UPDATE document SET check_status=?, check_notes=? WHERE id=?",
                 ("ok" if ok else "rejected", "validé" if ok else "refusé", document_id))
    conn.commit()
    add_activity(conn, row["customer_id"], "document",
                 f"Document {'validé' if ok else 'refusé'} : {documents.label(row['type'])}")


def list_documents(conn: sqlite3.Connection, customer_id: int) -> list[sqlite3.Row]:
    return conn.execute("SELECT * FROM document WHERE customer_id=? ORDER BY id",
                        (customer_id,)).fetchall()


def document_status(conn: sqlite3.Connection, customer_id: int, required: list[str]) -> dict[str, str]:
    """Status of each required document: ok | warning (to check) | rejected | missing.
    The latest document counts, but a refused one never hides an earlier valid one."""
    status = {doc: "missing" for doc in required}
    for row in list_documents(conn, customer_id):          # oldest first
        doc = row["type"]
        if doc not in status:
            continue
        if row["check_status"] == "rejected":
            if status[doc] == "missing":
                status[doc] = "rejected"
        else:
            status[doc] = row["check_status"] or "ok"
    return status


def purge_finished_documents(conn: sqlite3.Connection, older_than_days: int,
                             company_id: int = CO, now: datetime | None = None) -> int:
    """Delete the document files and devis PDFs of finished files (paid or lost) after the
    retention time. Keeps less personal data and less storage. Returns the number of files deleted."""
    limit = ((now or datetime.now()) - timedelta(days=older_than_days)).strftime(NOW_FORMAT)
    finished = " JOIN customer c ON c.id=x.customer_id WHERE c.company_id=? AND c.status IN ('paid','lost')" \
               " AND c.stage_since<=?"
    rows = conn.execute("SELECT x.id, x.file_path, x.customer_id FROM document x" + finished
                        + " AND x.file_path IS NOT NULL", (company_id, limit)).fetchall()
    pdfs = conn.execute("SELECT x.id, x.pdf_path, x.customer_id FROM offer x" + finished
                        + " AND x.pdf_path IS NOT NULL AND x.pdf_path<>''", (company_id, limit)).fetchall()
    for row in rows:
        Path(row["file_path"]).unlink(missing_ok=True)
        conn.execute("UPDATE document SET file_path=NULL,"
                     " check_notes=COALESCE(check_notes, '') || ' (fichier supprimé)' WHERE id=?",
                     (row["id"],))
    for row in pdfs:
        Path(row["pdf_path"]).unlink(missing_ok=True)
        conn.execute("UPDATE offer SET pdf_path='' WHERE id=?", (row["id"],))
    conn.commit()
    for customer_id in {row["customer_id"] for row in [*rows, *pdfs]}:
        add_activity(conn, customer_id, "document", "Documents supprimés (dossier terminé)")
    return len(rows) + len(pdfs)


# ---------- messages ----------

def add_message(conn: sqlite3.Connection, customer_id: int, sender: str, body: str,
                needs_installer: bool = False) -> int:
    """sender: customer | agent | installer. An installer reply closes the waiting questions."""
    if sender not in ("customer", "agent", "installer"):
        raise ValueError(f"unknown sender: {sender}")
    cur = conn.execute(
        "INSERT INTO message (company_id, customer_id, sender, body, needs_installer, created_at)"
        " SELECT company_id, id, ?, ?, ?, ? FROM customer WHERE id=?",
        (sender, body, int(needs_installer), _now(), customer_id))
    if sender == "installer":
        conn.execute("UPDATE message SET needs_installer=0 WHERE customer_id=? AND id<?",
                     (customer_id, cur.lastrowid))
    conn.commit()
    label = {"customer": "Message du client", "agent": "Réponse de l'assistant",
             "installer": "Réponse de l'installateur"}[sender]
    add_activity(conn, customer_id, "message", f"{label} : {body[:80]}")
    return cur.lastrowid


def list_messages(conn: sqlite3.Connection, customer_id: int) -> list[sqlite3.Row]:
    """Oldest first, like a chat."""
    return conn.execute("SELECT * FROM message WHERE customer_id=? AND body<>'' ORDER BY id",
                        (customer_id,)).fetchall()


def customers_waiting_answer(conn: sqlite3.Connection, company_id: int = CO) -> list[Customer]:
    rows = conn.execute("SELECT * FROM customer WHERE company_id=? AND id IN"
                        " (SELECT customer_id FROM message WHERE needs_installer=1)"
                        " ORDER BY last_contact_at", (company_id,))
    return [_customer(r) for r in rows]


# ---------- daily limits (public pages) ----------

def use_quota(conn: sqlite3.Connection, key: str, limit: int, company_id: int = CO,
              today: date | None = None) -> bool:
    """Count one use of `key` today. False (and nothing counted) once the daily limit is reached."""
    day = (today or date.today()).isoformat()
    # one statement: two people clicking at the same moment cannot both pass the last free use
    cur = conn.execute("INSERT INTO quota_usage (company_id, day, key, count) VALUES (?, ?, ?, 1)"
                       " ON CONFLICT(company_id, day, key) DO UPDATE SET count=count+1 WHERE count<?",
                       (company_id, day, key, limit))
    conn.commit()
    return cur.rowcount == 1


def quota_used(conn: sqlite3.Connection, key: str, company_id: int = CO, today: date | None = None) -> int:
    """Uses of `key` counted today (without counting one more)."""
    row = conn.execute("SELECT count FROM quota_usage WHERE company_id=? AND day=? AND key=?",
                       (company_id, (today or date.today()).isoformat(), key)).fetchone()
    return row["count"] if row else 0


# ---------- team accounts ----------

ROLES = {"owner": "Responsable", "sales": "Commercial"}
MIN_PASSWORD = 6


def _member(row: sqlite3.Row) -> Member:
    return Member(id=row["id"], name=row["name"], role=row["role"], active=bool(row["active"]),
                  company_id=row["company_id"], password_stamp=row["password_hash"].split("$", 1)[0])


def _check_new_password(password: str) -> None:
    if len(password) < MIN_PASSWORD:
        raise ValueError(f"Mot de passe trop court ({MIN_PASSWORD} caractères minimum).")


def add_member(conn: sqlite3.Connection, name: str, role: str, password: str,
               company_id: int = CO) -> Member:
    """New account. Raises ValueError (French message) for an empty name, a name already used
    or a short password."""
    name = " ".join(name.split())
    if not name:
        raise ValueError("Entrez le nom.")
    if role not in ROLES:
        raise ValueError(f"unknown role: {role}")
    _check_new_password(password)
    try:
        cur = conn.execute("INSERT INTO team_member (company_id, name, role, password_hash, created_at)"
                           " VALUES (?, ?, ?, ?, ?)",
                           (company_id, name, role, security.hash_password(password), _now()))
    except sqlite3.IntegrityError:
        raise ValueError(f"« {name} » a déjà un compte.") from None
    conn.commit()
    return get_member(conn, cur.lastrowid, company_id)


def add_first_owner(conn: sqlite3.Connection, name: str, password: str, company_id: int = CO) -> Member:
    """First use: the responsable creates their account. Refused once any account exists."""
    if has_accounts(conn, company_id):
        raise ValueError("Le compte du responsable existe déjà. Connectez-vous.")
    return add_member(conn, name, "owner", password, company_id)


def has_accounts(conn: sqlite3.Connection, company_id: int = CO) -> bool:
    return conn.execute("SELECT 1 FROM team_member WHERE company_id=? LIMIT 1",
                        (company_id,)).fetchone() is not None


def get_member(conn: sqlite3.Connection, member_id: int, company_id: int = CO) -> Member | None:
    row = conn.execute("SELECT * FROM team_member WHERE id=? AND company_id=?",
                       (member_id, company_id)).fetchone()
    return _member(row) if row else None


def list_members(conn: sqlite3.Connection, company_id: int = CO, active_only: bool = False) -> list[Member]:
    """Responsables first, then by name."""
    sql = "SELECT * FROM team_member WHERE company_id=?" + (" AND active=1" if active_only else "")
    return [_member(r) for r in conn.execute(sql + " ORDER BY role<>'owner', name", (company_id,))]


def team_names(conn: sqlite3.Connection, company_id: int = CO) -> list[str]:
    """Names of the active team, to assign customers."""
    return [m.name for m in list_members(conn, company_id, active_only=True)]


def login(conn: sqlite3.Connection, member_id: int, password: str, company_id: int = CO) -> Member | None:
    """The member when the password is right and the account is active, otherwise None."""
    row = conn.execute("SELECT * FROM team_member WHERE id=? AND company_id=? AND active=1",
                       (member_id, company_id)).fetchone()
    if row is None or not security.check_password(password, row["password_hash"]):
        return None
    return _member(row)


def set_member_password(conn: sqlite3.Connection, member_id: int, password: str,
                        company_id: int = CO) -> None:
    """New password (new salt): the person's other open sessions are closed."""
    _check_new_password(password)
    conn.execute("UPDATE team_member SET password_hash=? WHERE id=? AND company_id=?",
                 (security.hash_password(password), member_id, company_id))
    conn.commit()


def set_member_active(conn: sqlite3.Connection, member_id: int, active: bool, company_id: int = CO) -> None:
    """Deactivate (the person is logged out at once) or reactivate an account.
    The last active responsable cannot be deactivated."""
    member = get_member(conn, member_id, company_id)
    if member is None:
        raise KeyError(f"member {member_id} not found")
    if not active and member.is_owner:
        owners = conn.execute("SELECT COUNT(*) FROM team_member WHERE company_id=? AND role='owner'"
                              " AND active=1", (company_id,)).fetchone()[0]
        if owners <= 1:
            raise ValueError("Il faut au moins un responsable actif.")
    conn.execute("UPDATE team_member SET active=? WHERE id=?", (int(active), member_id))
    conn.commit()


# ---------- companies and settings ----------

def slugify(name: str) -> str:
    """'Soleil Sousse SARL' -> 'soleil-sousse-sarl' (website address)."""
    text = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", text).strip("-") or "installateur"


def get_company_by_slug(conn: sqlite3.Connection, slug: str) -> int | None:
    row = conn.execute("SELECT id FROM company WHERE slug=?", (slug,)).fetchone()
    return row["id"] if row else None


def get_settings(conn: sqlite3.Connection, company_id: int = CO) -> Settings:
    """Saved settings, or the defaults from data/defaults.json. New fields get their default."""
    row = conn.execute("SELECT settings_json FROM company WHERE id=?", (company_id,)).fetchone()
    defaults = asdict(reference.default_settings())
    if row is None or not row["settings_json"]:
        return Settings(**defaults)
    saved = json.loads(row["settings_json"])
    return Settings(**{k: saved.get(k, v) for k, v in defaults.items()})


def save_settings(conn: sqlite3.Connection, s: Settings, company_id: int = CO) -> None:
    conn.execute("INSERT INTO company (id, name, logo, phone, settings_json, slug, created_at)"
                 " VALUES (?, ?, ?, ?, ?, ?, ?)"
                 " ON CONFLICT(id) DO UPDATE SET name=excluded.name, logo=excluded.logo,"
                 " phone=excluded.phone, settings_json=excluded.settings_json, slug=excluded.slug",
                 (company_id, s.company_name, s.logo_path, s.phone,
                  json.dumps(asdict(s), ensure_ascii=False), slugify(s.company_name), _now()))
    conn.commit()
