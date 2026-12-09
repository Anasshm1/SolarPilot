"""SolarPilot API: FastAPI around the solarpilot/ package (core, db, ai, output).

The React screens (web/) only display what this API returns: every business rule stays in Python.
The same server also serves the built screens, so the CRM and the customer space have one address.
Start from the repo root:  .venv/Scripts/python -m scripts.start      (with the installer website)
"""
import io
import json
import os
import secrets
import time
from dataclasses import asdict
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Literal
from urllib.parse import quote

from fastapi import Depends, FastAPI, File, Form, HTTPException, Request, Response, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from PIL import Image
from pydantic import BaseModel, Field

from solarpilot import config, network, reference
from solarpilot.ai import agent
from solarpilot.ai.bill_reader import read_bill
from solarpilot.ai.roof_reader import read_roof
from solarpilot.ai.paperwork import AI_PREFIX, check_document, customer_reason
from solarpilot.config import DAILY_LIMITS, DEFAULT_COMPANY_ID, DOCUMENT_RETENTION_DAYS, FOLLOW_UP_DAYS, LEAD_SOURCES
from solarpilot.core import stages
from solarpilot.core.documents import ALL_DOCS, CUSTOMER_DOCS, CUSTOMER_HELP, DOC_LABELS, EXTRA_DOCS, REQUIRED_DOCS
from solarpilot.core.finance import kit_category
from solarpilot.core.offer import bill_from_amount, build_offers, monthly_bill, savings_range
from solarpilot.db import metrics
from solarpilot.db import repositories as repo
from solarpilot.db.connection import connect, get_connection
from solarpilot.errors import LLMError, SolarPilotError, UnreadableImageError
from solarpilot.files import (MAX_360_BYTES, MAX_BYTES, file_zip, is_360, is_image, photo_problem, purge_old_data,
                              save_upload, zip_name)
from solarpilot.formatting import days_since, first_name, format_dt_round
from solarpilot.models import BILL_FIELDS, BillData, Customer, DocumentCheck, Member, Settings
from solarpilot.output.offer_pdf import build_offer_pdf
from solarpilot.output.whatsapp import (followup_message, offer_message, space_code, space_link, space_message,
                                        stage_message, tel_link, wa_link)

get_connection().close()          # create or upgrade the database once, at start

# The API description (/docs) lists every route: shown only when asked, SOLARPILOT_API_DOCS=1 (e.g. for a demo).
DOCS = os.getenv("SOLARPILOT_API_DOCS") == "1"
app = FastAPI(title="SolarPilot API", version="2.0", redoc_url=None, docs_url="/docs" if DOCS else None,
              openapi_url="/openapi.json" if DOCS else None)

# ---------- words shown on the screens ----------
STATUS_LABELS = {key: s.label for key, s in stages.BY_KEY.items()}
TEMPERATURES = {"hot": ("Chaud", "hot"), "warm": ("Tiède", "warm"), "cold": ("Froid", "cold")}
TEMPERATURE_ORDER = {"hot": 0, "warm": 1, "": 2, "cold": 3}
SENDER_LABELS = {"customer": "Client", "agent": "Assistant", "installer": "Vous"}
DOC_CHIPS = {"ok": ("Validé", "ok"), "warning": ("À vérifier", "info"), "rejected": ("Refusé", "bad"),
             "missing": ("Manquant", "neutral")}
PAPER_CHIPS = {"ok": ("Reçu et vérifié", "ok"), "warning": ("En vérification", "info"),
               "rejected": ("À refaire", "bad"), "missing": ("À envoyer", "neutral")}
WHO = {"vous": "À vous de jouer.", "installateur": "C'est à nous : rien à faire pour vous pour l'instant.",
       "STEG": "C'est à la STEG : nous suivons le dossier pour vous."}
REDO = "Photo floue ou incomplète. Envoyez une photo nette du papier entier."
ROOF_SIDES = {"roof_front": "Côté devant", "roof_back": "Côté derrière", "roof_left": "Côté gauche",
              "roof_right": "Côté droit"}
PROBLEM_KINDS = ["Panneaux", "Onduleur", "Compteur / STEG", "Autre"]
STUCK_TEXT = {"signed": "Papiers pas complets", "file_complete": "Dossier complet, pas encore déposé",
              "submitted": "À la STEG", "installed": "Installé, pas encore payé"}
PERIOD_TEXT = {30: "Sur les 30 derniers jours, comparé aux 30 jours d'avant.",
               90: "Sur les 90 derniers jours, comparé aux 90 jours d'avant.",
               365: "Sur les 12 derniers mois, comparé aux 12 mois d'avant."}
DAYS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]
MONTHS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre",
          "novembre", "décembre"]
FILE_TYPES = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".webp": "image/webp",
              ".pdf": "application/pdf"}
ROOF_CHOICES = {"roof_360": "Photo 360° (recommandée)", **ROOF_SIDES}
BILL_MONTHS = [2, 1, 3, 4, 6, 12]
SIZE_NAMES = {1: ["Conseillé"], 2: ["Petit", "Conseillé"], 3: ["Petit", "Moyen", "Conseillé"]}
MAX_SITE_PHOTOS = 6
MAX_MB = MAX_BYTES // (1024 * 1024)
UPLOAD_HEADER = "x-solarpilot"
MAX_FORM_BYTES = 64 * 1024 * 1024        # 6 website photos of 10 MB; deploy/nginx.conf has the same limit


# ---------- security: JSON only, headers, French errors ----------

@app.middleware("http")
async def guard(request: Request, call_next):
    """Every write is JSON, or a file form carrying the X-SolarPilot header: a form on another website can send
    neither without the browser asking this server first (and it says no)."""
    if request.method in ("POST", "PUT", "DELETE"):
        kind = request.headers.get("content-type", "")
        files = kind.startswith("multipart/form-data") and request.headers.get(UPLOAD_HEADER) == "1"
        if not (kind.startswith("application/json") or files):
            return JSONResponse({"detail": "JSON attendu."}, status_code=415)
        # shortcut: a request without Content-Length (chunked) is not measured here; Nginx limits it in production
        if int(request.headers.get("content-length") or 0) > MAX_FORM_BYTES:
            return JSONResponse({"detail": "Fichiers trop lourds."}, status_code=413)
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "same-origin"
    response.headers["X-Frame-Options"] = "DENY"
    return response


@app.exception_handler(RequestValidationError)
async def invalid(_request: Request, _exc: RequestValidationError):
    return JSONResponse({"detail": "Vérifiez les champs du formulaire."}, status_code=422)


def get_db():
    """One SQLite connection per request, closed after it (WAL: readers never block the writer)."""
    conn = connect()
    try:
        yield conn
    finally:
        conn.close()


DB = Depends(get_db)

# ---------- sessions: an HttpOnly cookie the page's JavaScript cannot read ----------

TEAM_COOKIE, SPACE_COOKIE = "sp_team", "sp_space"
SESSION_HOURS = 12
NO_SESSION = "Connectez-vous."
# shortcut: sessions live in memory: a restart logs everyone out, and behind Nginx each browser must stay
# on one copy (cookie sp_node in deploy/nginx.conf); move them to the database to drop both limits
_sessions: dict[str, dict] = {}


def open_session(request: Request, response: Response, cookie: str, **data) -> None:
    token = secrets.token_urlsafe(32)
    _sessions[token] = {**data, "at": time.time()}
    response.set_cookie(cookie, token, max_age=SESSION_HOURS * 3600, httponly=True, samesite="lax",
                        secure=request.url.scheme == "https")     # also behind Nginx (uvicorn --proxy-headers)


def member(request: Request, conn) -> Member:
    """The logged-in team member, checked on every call: a deactivated
    account, a changed password or a session older than 12 hours is closed at once."""
    token = request.cookies.get(TEAM_COOKIE, "")
    s = _sessions.get(token)
    if s is None or "member_id" not in s:
        raise HTTPException(401, NO_SESSION)
    m = repo.get_member(conn, s["member_id"])
    reason = ("Ce compte a été désactivé par le responsable." if m is None or not m.active
              else "Le mot de passe de ce compte a été changé. Reconnectez-vous." if m.password_stamp != s["stamp"]
              else f"Session terminée après {SESSION_HOURS} heures. Reconnectez-vous."
              if time.time() - s["at"] > SESSION_HOURS * 3600 else "")
    if reason:
        _sessions.pop(token, None)
        raise HTTPException(401, reason)
    repo.set_actor(m.name)        # the timeline says who did what (a ContextVar: one per request)
    return m


# ---------- small helpers ----------

def chip(text: str, kind: str = "neutral") -> dict:
    return {"text": text, "kind": kind}


def temperature(c: Customer) -> dict | None:
    """Hot, warm or cold, only while the customer is a new contact."""
    if c.status != "contact" or c.temperature not in TEMPERATURES:
        return None
    return chip(*TEMPERATURES[c.temperature])


def row(c: Customer, detail: str) -> dict:
    """One customer on a card: name, step, heat, one line of detail."""
    return {"id": c.id, "name": c.name, "stage": chip(STATUS_LABELS[c.status], "bad" if c.status == "lost" else "neutral"),
            "temperature": temperature(c), "detail": detail}


def day_month(text: str) -> str:
    return f"{text[8:10]}/{text[5:7]}"            # '2026-12-09 10:30:00' -> '09/12'


def kpi(label: str, value: str, delta: str, kind: str = "flat") -> dict:
    return {"label": label, "value": value, "delta": delta, "kind": kind}


def find_customer(conn, customer_id: int) -> Customer:
    try:
        return repo.get_customer(conn, customer_id)          # only within the company
    except KeyError:
        raise HTTPException(404, "Client introuvable.")


def send_file(path: str | None) -> FileResponse:
    """A stored file (path from the database, never from the visitor), known types only."""
    file = Path(path) if path else None
    if file is None or not file.is_file() or file.suffix.lower() not in FILE_TYPES:
        raise HTTPException(404, "Fichier introuvable.")
    return FileResponse(file, media_type=FILE_TYPES[file.suffix.lower()])


def pano(path: str | None) -> Response:
    """A 360° photo as a JPEG at most 4096 px wide: most phones cannot turn a bigger one."""
    file = Path(path) if path else None
    if file is None or not file.is_file():
        raise HTTPException(404, "Fichier introuvable.")
    with Image.open(file) as image:
        image = image.convert("RGB")
        image.thumbnail((4096, 4096))
        out = io.BytesIO()
        image.save(out, "JPEG", quality=85)
    return Response(out.getvalue(), media_type="image/jpeg")


def owner(request: Request, conn) -> Member:
    m = member(request, conn)
    if not m.is_owner:
        raise HTTPException(403, "Réservé au responsable.")
    return m


# ---------- files sent with a form: photos and PDFs ----------

def read_upload(upload: UploadFile, max_bytes: int = MAX_BYTES) -> bytes:
    """The file's bytes; never more than the limit in memory."""
    data = upload.file.read(max_bytes + 1)
    if len(data) > max_bytes:
        raise HTTPException(400, f"Fichier trop lourd ({max_bytes // (1024 * 1024)} Mo maximum).")
    return data


def store(c: Customer, kind: str, filename: str, data: bytes, max_bytes: int = MAX_BYTES) -> Path:
    """Saved under storage/uploads/<company>/<customer>/; the name never contains the customer's name."""
    try:
        return save_upload(c.company_id, c.id, kind, filename, data, max_bytes)
    except ValueError as exc:                         # not a photo or a PDF, too heavy, unreadable
        raise HTTPException(400, str(exc))


def receive(conn, c: Customer, kind: str, filename: str, data: bytes, check_blur: bool = True,
            max_bytes: int = MAX_BYTES) -> Path:
    """The checks every file from a customer goes through: a usable photo, the day's limit, type and size."""
    if problem := photo_problem(data, filename, check_blur=check_blur):
        raise HTTPException(400, problem)
    if not repo.use_quota(conn, f"space_upload:{c.id}", DAILY_LIMITS["space_upload"], c.company_id):
        raise HTTPException(429, "Beaucoup de fichiers envoyés aujourd'hui. Réessayez demain.")
    return store(c, kind, filename, data, max_bytes)


# ---------- login ----------

class Login(BaseModel):
    member_id: int
    password: str = Field(max_length=200)


class FirstAccount(BaseModel):
    name: str = Field(max_length=80)
    password: str = Field(max_length=200)
    again: str = Field(max_length=200)


@app.get("/api/session")
def session(request: Request, conn=DB):
    settings = repo.get_settings(conn)
    out = {"company_name": settings.company_name, "member": None}
    try:
        m = member(request, conn)
        out["member"] = {"id": m.id, "name": m.name, "is_owner": m.is_owner, "role": repo.ROLES[m.role]}
    except HTTPException as exc:
        out["reason"] = "" if exc.detail == NO_SESSION else exc.detail
        out["first_use"] = not repo.has_accounts(conn)
        out["accounts"] = [{"id": a.id, "label": f"{a.name} ({repo.ROLES[a.role]})"}
                           for a in repo.list_members(conn, active_only=True)]
    return out


@app.post("/api/login")
def login(body: Login, request: Request, response: Response, conn=DB):
    fails = f"login_fail:{body.member_id}"      # counted per account: another browser does not reset it
    if repo.quota_used(conn, fails) >= DAILY_LIMITS["login_fail"]:
        raise HTTPException(429, "Trop d'essais aujourd'hui avec ce compte. Réessayez demain.")
    m = repo.login(conn, body.member_id, body.password)
    if m is None:
        repo.use_quota(conn, fails, DAILY_LIMITS["login_fail"])
        time.sleep(1)                           # slows down password guessing
        raise HTTPException(401, "Mot de passe incorrect.")
    open_session(request, response, TEAM_COOKIE, member_id=m.id, stamp=m.password_stamp)
    return {"ok": True}


@app.post("/api/first-account")
def first_account(body: FirstAccount, request: Request, response: Response, conn=DB):
    if body.password != body.again:
        raise HTTPException(400, "Les deux mots de passe sont différents.")
    try:
        m = repo.add_first_owner(conn, body.name, body.password)   # refused once any account exists
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    open_session(request, response, TEAM_COOKIE, member_id=m.id, stamp=m.password_stamp)
    return {"ok": True}


@app.post("/api/logout")
def logout(request: Request, response: Response):
    _sessions.pop(request.cookies.get(TEAM_COOKIE, ""), None)
    response.delete_cookie(TEAM_COOKIE)
    return {"ok": True}


# ---------- today ----------

def task(conn, settings: Settings, c: Customer, reason: str) -> dict:
    """One task of the day: the button does the task (call, follow-up, answer), "Fait" closes it."""
    kind = ("question" if reason.startswith("Question")
            else "problem" if reason.startswith(("Problème", "Avis client"))
            else "call" if reason.endswith("appeler") else "followup" if reason.startswith("Relancer")
            else "reminder")
    action = {"label": "Répondre" if kind == "question" else "Ouvrir", "href": None}
    if kind == "call" and c.phone:
        action = {"label": "Appeler", "href": tel_link(c.phone)}
    elif kind == "followup" and c.phone:
        published = repo.latest_offer(conn, c.id, published_only=True) is not None
        action = {"label": "Relancer", "href": wa_link(c.phone, followup_message(c, settings, published))}
    return {**row(c, reason), "action": action, "done": None if kind in ("question", "problem") else kind}


@app.get("/api/today")
def today_view(request: Request, conn=DB):
    me = member(request, conn)
    settings = repo.get_settings(conn)
    today = date.today()
    days = [today - timedelta(days=today.weekday()) + timedelta(days=i) for i in range(14)]   # from Monday
    planned = [c for c in repo.list_customers(conn) if c.next_action and c.next_action_date
               and days[0] <= c.next_action_date <= days[-1] and c.status not in stages.FINISHED]
    who = None if me.is_owner else me.name
    waiting_n, waiting_dt = metrics.at_stage(conn, "offer_sent", who)
    blocked = sum(len(people) for _, _, people in metrics.stuck(conn, who))
    signed = metrics.activity(conn, metrics.Period(30, datetime.now()), who).signed
    by_day = {d: [c for c in planned if c.next_action_date == d] for d in days}
    return {
        "caption": f"{DAYS[today.weekday()].capitalize()} {today.day} {MONTHS[today.month - 1]} · "
                   f"{settings.company_name}",
        "site_url": network.site_url(),
        "kpis": [kpi("Devis en attente", str(waiting_n), format_dt_round(waiting_dt)),
                 kpi("Dossiers bloqués", str(blocked), "détail : Tableau de bord" if blocked else "aucun"),
                 kpi("Signés", str(signed), f"30 derniers jours · {'équipe' if who is None else 'vos clients'}"),
                 kpi("Rappels cette semaine", str(sum(1 for c in planned if c.next_action_date <= days[6])),
                     "voir l'agenda en bas")],
        "tasks": [task(conn, settings, c, reason) for c, reason in repo.today_tasks(conn, FOLLOW_UP_DAYS)],
        "calendar": [{"day": d.day, "kind": "today" if d == today else "past" if d < today else "",
                      "names": [c.name for c in by_day[d]]} for d in days],
        "coming": [{"title": f"{DAYS[d.weekday()].capitalize()} {d.day} {MONTHS[d.month - 1]}",
                    "rows": [row(c, c.next_action) for c in cs]} for d, cs in by_day.items() if d > today and cs],
    }


class Done(BaseModel):
    kind: Literal["call", "followup", "reminder"]
    days: Literal[0, 1, 3, 7]


@app.post("/api/customers/{customer_id}/done")
def done(customer_id: int, body: Done, request: Request, conn=DB):
    """A call, a follow-up or a reminder is done; the next reminder is planned in the same tap."""
    member(request, conn)
    c = find_customer(conn, customer_id)
    if body.kind == "reminder":
        repo.complete_next_action(conn, c.id)
    else:
        repo.touch(conn, c.id, "Client appelé" if body.kind == "call" else "Client relancé")
    if body.days:
        repo.set_next_action(conn, c.id, "Relancer le devis" if body.kind == "followup" else "Rappeler",
                             date.today() + timedelta(days=body.days))
    return {"ok": True}


# ---------- customers ----------

class NewContact(BaseModel):
    name: str = Field(max_length=80)
    phone: str = Field("", max_length=20)
    source: str = ""
    salesperson: str = ""
    note: str = Field("", max_length=500)


@app.get("/api/options")
def options(request: Request, conn=DB):
    me = member(request, conn)
    return {"stages": [{"key": k, "label": STATUS_LABELS[k]} for k in [*stages.KEYS, "lost"]],
            "sources": LEAD_SOURCES, "team": repo.team_names(conn), "lost_reasons": stages.LOST_REASONS,
            "me": me.name}


@app.get("/api/customers")
def customers(request: Request, search: str = "", stage: str = "all", mine: bool = False, conn=DB):
    me = member(request, conn)
    if stage != "all" and stage not in stages.BY_KEY:
        raise HTTPException(400, "Étape inconnue.")
    found = repo.list_customers(conn, None if stage == "all" else stage, search.strip()[:80], me.name if mine else "")
    found.sort(key=lambda c: (c.status in stages.FINISHED, TEMPERATURE_ORDER.get(c.temperature, 2),
                              -days_since(c.stage_since)))
    rows = []
    for c in found:
        detail = f"Depuis {days_since(c.stage_since)} j · {c.salesperson or 'non attribué'}"
        rows.append(row(c, detail + (f" · {c.next_action}" if c.next_action else "")))
    return {"total": len(repo.list_customers(conn)), "rows": rows}


@app.post("/api/customers")
def new_contact(body: NewContact, request: Request, conn=DB):
    member(request, conn)
    settings = repo.get_settings(conn)
    if not body.name.strip():
        raise HTTPException(400, "Entrez le nom.")
    if body.source not in LEAD_SOURCES or body.salesperson not in ["", *repo.team_names(conn)]:
        raise HTTPException(400, "Vérifiez la source et le commercial.")
    c = Customer(id=None, name=body.name.strip(), phone=body.phone.strip(), address="", steg_ref="",
                 region=settings.region, status="contact", source=body.source, salesperson=body.salesperson)
    repo.save_customer(conn, c)
    if body.note.strip():
        repo.add_note(conn, c.id, body.note.strip())
    return {"id": c.id}


def whatsapp_text(c: Customer, settings: Settings, published: bool) -> str:
    """The message that fits the step: step news, a reminder about the devis, or the space link."""
    if c.status in ("paid", "lost"):
        return f"Bonjour {first_name(c.name)}, "
    return stage_message(c) or (followup_message(c, settings, published) if c.status == "offer_sent"
                                else space_message(c, settings))


@app.get("/api/customers/{customer_id}")
def customer(customer_id: int, request: Request, conn=DB):
    member(request, conn)
    settings = repo.get_settings(conn)
    c = find_customer(conn, customer_id)
    published = repo.latest_offer(conn, c.id, published_only=True) is not None
    position, total = stages.progress(c.status)
    nxt = stages.next_stage(c.status)
    link = space_link(c)

    offer = repo.latest_offer(conn, c.id)
    offer_out = None
    if offer:
        offer_out = {"id": offer["id"], "system": f"{offer['panels']} panneaux · {offer['kwp']:.2f} kWc".replace(".", ","),
                     "price": format_dt_round(offer["price"] or 0), "savings": f"{offer['savings']:.0f} DT/mois",
                     "published": bool(offer["published"]),
                     "has_pdf": bool(offer["pdf_path"]) and Path(offer["pdf_path"]).is_file()}

    status = repo.document_status(conn, c.id, ALL_DOCS)
    docs = repo.list_documents(conn, c.id)
    latest = {d["type"]: d["id"] for d in docs}                       # a newer copy replaces a refused one
    to_review = []
    for d in docs:
        notes = d["check_notes"] or ""
        by_ai = d["check_status"] == "rejected" and notes.startswith(AI_PREFIX) and latest[d["type"]] == d["id"]
        if (d["check_status"] != "warning" and not by_ai) or not d["file_path"] or not Path(d["file_path"]).is_file():
            continue
        to_review.append({"id": d["id"], "title": "Refusé automatiquement (IA)" if by_ai else "À vérifier",
                          "label": DOC_LABELS.get(d["type"], d["type"]), "by_ai": by_ai,
                          "who": "le client" if d["sent_by"] == "customer" else "vous",
                          "notes": notes if notes.startswith(AI_PREFIX) else "",
                          "pdf": Path(d["file_path"]).suffix.lower() == ".pdf"})
    roof = {d["type"]: d["id"] for d in docs if d["type"] in ("roof_360", *ROOF_SIDES)
            and d["file_path"] and Path(d["file_path"]).is_file()}
    valid = sum(1 for d in REQUIRED_DOCS if status[d] == "ok")
    extras = [f"{DOC_LABELS[d]} : {DOC_CHIPS[status[d]][0].lower()}" for d in EXTRA_DOCS if status[d] != "missing"]
    messages = repo.list_messages(conn, c.id)
    review = repo.get_review(conn, c.id)
    names = repo.team_names(conn)

    return {
        "id": c.id, "name": c.name,
        "facts": " · ".join([c.phone or "pas de téléphone"] + ([f"Source : {c.source.lower()}"] if c.source else [])
                            + [f"Commercial : {c.salesperson or 'non attribué'}"]),
        "temperature": temperature(c),
        "project": c.temperature_reason if c.status == "contact" else "",
        "tel": tel_link(c.phone) if c.phone else None,
        "whatsapp": wa_link(c.phone, whatsapp_text(c, settings, published)) if c.phone else None,
        "reachable": network.reachable_from_phone(link),
        "first_name": first_name(c.name),
        "stage": {"key": c.status, "label": STATUS_LABELS[c.status], "days": days_since(c.stage_since),
                  "position": position, "total": total, "labels": [s.label for s in stages.STAGES],
                  "lost_reason": c.lost_reason or "", "next": nxt.label if nxt and c.status != "contact" else None},
        "done": {"kind": "call", "label": "Appel fait"} if c.status == "contact"
        else {"kind": "followup", "label": "Relance faite"} if c.status == "offer_sent" else None,
        "can_lose": c.status not in ("lost", "paid"),
        "lost_reasons": stages.LOST_REASONS,
        "offer": offer_out,
        "publish_whatsapp": wa_link(c.phone, f"Bonjour {first_name(c.name)}, votre étude solaire est prête dans "
                                             f"votre espace : {link} — {settings.company_name}") if c.phone else None,
        "next_action": {"text": c.next_action,
                        "date": f"{c.next_action_date:%d/%m/%Y}" if c.next_action_date else "",
                        "late": bool(c.next_action_date and c.next_action_date < date.today())}
        if c.next_action else None,
        "problems": [{"id": p["id"], "kind": p["kind"], "date": day_month(p["created_at"]), "text": p["text"],
                      "photo": ("pdf" if p["photo_path"].lower().endswith(".pdf") else "image")
                      if p["photo_path"] and Path(p["photo_path"]).is_file() else None}
                     for p in repo.list_problems(conn, c.id) if not p["solved_at"]],
        "review": {"id": review["id"], "stars": review["stars"], "status": review["status"],
                   "status_text": repo.REVIEW_STATUS[review["status"]], "text": review["text"],
                   "signed_as": repo.public_name(c.name, c.address)} if review else None,
        "documents": {"valid": valid, "required": len(REQUIRED_DOCS),
                      "rows": [{"label": DOC_LABELS[d], "chip": chip(*DOC_CHIPS[status[d]])} for d in REQUIRED_DOCS],
                      "extras": ", ".join(extras), "complete_hint": valid == len(REQUIRED_DOCS) and c.status == "signed",
                      "to_review": to_review,
                      "roof": [{"id": i, "label": "Toit en 360°" if t == "roof_360" else ROOF_SIDES[t],
                                "pano": t == "roof_360"} for t, i in roof.items()],
                      "types": [{"key": d, "label": DOC_LABELS[d]} for d in ALL_DOCS]},
        "messages": [{"mine": m["sender"] == "installer", "needs": bool(m["needs_installer"]), "body": m["body"],
                      "meta": f"{SENDER_LABELS[m['sender']]} · {day_month(m['created_at'])} {m['created_at'][11:16]}"}
                     for m in messages],
        "waiting": sum(1 for m in messages if m["needs_installer"]),
        "timeline": [{"when": f"{day_month(t['created_at'])} {t['created_at'][11:16]}", "text": t["text"],
                      "actor": t["actor"]} for t in repo.timeline(conn, c.id)],
        "info": {"name": c.name, "phone": c.phone, "address": c.address, "steg_ref": c.steg_ref,
                 "salesperson": c.salesperson, "source": c.source,
                 "team": ["", *names, *([c.salesperson] if c.salesperson and c.salesperson not in names else [])],
                 "sources": ["", *LEAD_SOURCES]},
        "space": {"link": link, "code": space_code(c),
                  "whatsapp": wa_link(c.phone, space_message(c, settings)) if c.phone else None},
    }


class StageChange(BaseModel):
    action: Literal["next", "lost", "reopen"]
    reason: str = ""


@app.post("/api/customers/{customer_id}/stage")
def change_stage(customer_id: int, body: StageChange, request: Request, conn=DB):
    member(request, conn)
    c = find_customer(conn, customer_id)
    if body.action == "next":
        nxt = stages.next_stage(c.status)
        if nxt is None or c.status == "contact":              # "contact" moves on with a devis
            raise HTTPException(400, "Cette étape ne peut pas avancer ici.")
        repo.update_status(conn, c.id, nxt.key)
        return {"label": nxt.label}
    if body.action == "lost":
        if c.status in ("lost", "paid") or body.reason not in stages.LOST_REASONS:
            raise HTTPException(400, "Choisissez une raison.")
        repo.update_status(conn, c.id, "lost", body.reason)
    elif c.status == "lost":
        repo.update_status(conn, c.id, "contact")
    return {"ok": True}


@app.post("/api/customers/{customer_id}/publish")
def publish(customer_id: int, request: Request, conn=DB):
    member(request, conn)
    offer = repo.latest_offer(conn, find_customer(conn, customer_id).id)
    if offer is None or offer["published"]:
        raise HTTPException(400, "Aucun devis à publier.")
    repo.publish_offer(conn, offer["id"])
    return {"ok": True}


class NextAction(BaseModel):
    text: str = Field(min_length=1, max_length=200)
    when: date


@app.post("/api/customers/{customer_id}/next-action")
def next_action(customer_id: int, body: NextAction, request: Request, conn=DB):
    member(request, conn)
    if not body.text.strip():
        raise HTTPException(400, "Écrivez la prochaine action.")
    repo.set_next_action(conn, find_customer(conn, customer_id).id, body.text.strip(), body.when)
    return {"ok": True}


class Text(BaseModel):
    text: str = Field(min_length=1, max_length=1000)


@app.post("/api/customers/{customer_id}/notes")
def add_note(customer_id: int, body: Text, request: Request, conn=DB):
    member(request, conn)
    if body.text.strip():
        repo.add_note(conn, find_customer(conn, customer_id).id, body.text.strip())
    return {"ok": True}


@app.post("/api/customers/{customer_id}/messages")
def reply(customer_id: int, body: Text, request: Request, conn=DB):
    member(request, conn)
    c = find_customer(conn, customer_id)
    if not body.text.strip():
        raise HTTPException(400, "Écrivez votre réponse.")
    repo.add_message(conn, c.id, "installer", body.text.strip())
    return {"whatsapp": wa_link(c.phone, body.text.strip()) if c.phone else None}


class Info(BaseModel):
    name: str = Field(max_length=80)
    phone: str = Field("", max_length=20)
    address: str = Field("", max_length=200)
    steg_ref: str = Field("", max_length=40)
    salesperson: str = ""
    source: str = ""


@app.put("/api/customers/{customer_id}")
def save_info(customer_id: int, body: Info, request: Request, conn=DB):
    member(request, conn)
    c = find_customer(conn, customer_id)
    if body.salesperson not in ["", c.salesperson, *repo.team_names(conn)] or body.source not in ["", *LEAD_SOURCES]:
        raise HTTPException(400, "Vérifiez le commercial et la source.")
    c.name, c.phone, c.address = body.name.strip() or c.name, body.phone.strip(), body.address.strip()
    c.steg_ref, c.salesperson, c.source = body.steg_ref.strip(), body.salesperson, body.source
    repo.save_customer(conn, c)
    repo.add_activity(conn, c.id, "info", "Informations modifiées")
    return {"ok": True}


class Decision(BaseModel):
    ok: bool


@app.post("/api/customers/{customer_id}/documents/{document_id}/review")
def review_document(customer_id: int, document_id: int, body: Decision, request: Request, conn=DB):
    member(request, conn)
    if document_id not in {d["id"] for d in repo.list_documents(conn, find_customer(conn, customer_id).id)}:
        raise HTTPException(404, "Document introuvable.")
    repo.review_document(conn, document_id, body.ok)
    return {"ok": True}


@app.get("/api/customers/{customer_id}/documents/{document_id}/file")
def document_file(customer_id: int, document_id: int, request: Request, conn=DB):
    member(request, conn)
    docs = {d["id"]: d for d in repo.list_documents(conn, find_customer(conn, customer_id).id)}
    return send_file(docs[document_id]["file_path"] if document_id in docs else None)


@app.post("/api/customers/{customer_id}/problems/{problem_id}/solve")
def solve_problem(customer_id: int, problem_id: int, request: Request, conn=DB):
    member(request, conn)
    if problem_id not in {p["id"] for p in repo.list_problems(conn, find_customer(conn, customer_id).id)}:
        raise HTTPException(404, "Problème introuvable.")
    repo.solve_problem(conn, problem_id)
    return {"ok": True}


@app.get("/api/customers/{customer_id}/problems/{problem_id}/photo")
def problem_photo(customer_id: int, problem_id: int, request: Request, conn=DB):
    member(request, conn)
    found = {p["id"]: p for p in repo.list_problems(conn, find_customer(conn, customer_id).id)}
    return send_file(found[problem_id]["photo_path"] if problem_id in found else None)


class ReviewStatus(BaseModel):
    status: Literal["shown", "hidden"]


@app.post("/api/customers/{customer_id}/review")
def review_status(customer_id: int, body: ReviewStatus, request: Request, conn=DB):
    member(request, conn)
    review = repo.get_review(conn, find_customer(conn, customer_id).id)
    if review is None:
        raise HTTPException(404, "Aucun avis.")
    repo.set_review_status(conn, review["id"], body.status)
    return {"ok": True}


@app.get("/api/customers/{customer_id}/dossier.zip")
def dossier_zip(customer_id: int, request: Request, conn=DB):
    """The whole STEG file in one ZIP (validated documents, devis, summary), built on demand."""
    member(request, conn)
    c = find_customer(conn, customer_id)
    data = file_zip(conn, c, repo.get_settings(conn))
    repo.add_activity(conn, c.id, "document", "Dossier exporté en ZIP")
    return Response(data, media_type="application/zip",
                    headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quote(zip_name(c))}"})


@app.get("/api/customers/{customer_id}/offer.pdf")
def offer_pdf(customer_id: int, request: Request, conn=DB):
    member(request, conn)
    offer = repo.latest_offer(conn, find_customer(conn, customer_id).id)
    return send_file(offer["pdf_path"] if offer else None)


@app.post("/api/customers/{customer_id}/documents")
def add_document(customer_id: int, request: Request, doc_type: str = Form(""), file: UploadFile | None = File(None),
                 conn=DB):
    """A document added by the installer counts as validated."""
    member(request, conn)
    c = find_customer(conn, customer_id)
    if doc_type not in (*ALL_DOCS, "roof_360"):             # roof_360: the roof photo taken with the devis
        raise HTTPException(400, "Choisissez le type de document.")
    if file is None:
        raise HTTPException(400, "Choisissez un fichier.")
    max_bytes = MAX_360_BYTES if doc_type == "roof_360" else MAX_BYTES
    data = read_upload(file, max_bytes)
    if doc_type == "roof_360" and not (is_image(data) and is_360(data)):
        raise HTTPException(400, "Ce n'est pas une photo 360° : elle doit être deux fois plus large que haute.")
    path = store(c, doc_type, file.filename or "", data, max_bytes)
    repo.save_document(conn, c.id, DocumentCheck(doc_type, "ok", "ajouté par l'installateur"), str(path))
    return {"ok": True}


@app.get("/api/customers/{customer_id}/documents/{document_id}/pano")
def document_pano(customer_id: int, document_id: int, request: Request, conn=DB):
    member(request, conn)
    docs = {d["id"]: d for d in repo.list_documents(conn, find_customer(conn, customer_id).id)}
    d = docs.get(document_id)
    return pano(d["file_path"] if d and d["type"] == "roof_360" else None)


# ---------- new devis: Facture -> Devis -> Envoi ----------

class BillIn(BaseModel):
    """A bill as the screen sends it back: the values read by the AI, or typed by the installer."""
    is_steg_bill: bool = False
    complete: bool = False
    estimated_reading: bool = False
    steg_ref: str | None = Field(None, max_length=200)
    customer_name: str | None = Field(None, max_length=200)
    address: str | None = Field(None, max_length=400)
    period_start: date | None = None
    period_end: date | None = None
    months: int | None = Field(None, ge=0, le=36)
    electricity_kwh: float | None = Field(None, ge=0, le=10_000_000)
    power_kva: float | None = Field(None, ge=0, le=10_000)
    amount_to_pay_dt: float | None = Field(None, ge=0, le=100_000_000)
    uncertain_fields: list[str] = Field(default_factory=list, max_length=20)


TEXT_FIELDS = ("steg_ref", "customer_name", "address", "period_start", "period_end")


def bill_in(b: BillIn) -> BillData:
    data = b.model_dump()
    for name in ("period_start", "period_end"):
        data[name] = data[name].isoformat() if data[name] else None
    return BillData.from_json(data)


def bill_out(b: BillData) -> dict:
    values = {n: getattr(b, n).value for n in BILL_FIELDS}
    values |= {n: str(values[n]) for n in TEXT_FIELDS if values[n] is not None}
    return {"is_steg_bill": b.is_steg_bill, "complete": b.complete, "estimated_reading": b.estimated_reading,
            **values, "uncertain_fields": [n for n in BILL_FIELDS if getattr(b, n).uncertain]}


def offer_view(conn, bill: BillData, roof_panels: int | None = None) -> dict:
    """The bill, the values of its form, the line shown above the devis, and the sizes to choose from.
    roof_panels: the panels the roof holds (read by the AI, checked by the installer); no size goes above it."""
    kwh, kva = bill.electricity_kwh.value, bill.power_kva.value
    end = date.fromisoformat(bill.period_end.value) if bill.period_end.value else date.today()
    start = date.fromisoformat(bill.period_start.value) if bill.period_start.value else None
    months = int(bill.months.value or (round((end - start).days / 30.4) if start else 2)) or 1
    out = {"bill": bill_out(bill),
           "form": {"kwh": int(kwh or 0), "months": min(months, 12), "kva": int(kva or 0), "end": end.isoformat()},
           "line": (f"{float(kwh):,.0f} kWh en {months} mois".replace(",", " ")
                    + (f" · {float(kva):g} kVA" if kva else "")) if kwh else "",
           "check": bool(bill.electricity_kwh.uncertain or bill.amount_to_pay_dt.uncertain),
           "estimated": bill.estimated_reading, "options": [], "error": "", "roof_note": ""}
    if not kwh:
        return out
    settings = repo.get_settings(conn)
    try:
        usage, offers = build_offers(bill, settings, roof_panels)
        free = build_offers(bill, settings)[1] if roof_panels else offers
    except SolarPilotError as exc:
        return {**out, "error": str(exc)}
    yearly = sum(usage.kwh)
    if free[-1].option.panels > offers[-1].option.panels:          # the roof, not the bill, sets the size
        share = 100 * offers[-1].option.production_kwh / yearly if yearly else 0
        out["roof_note"] = (f"Le toit limite le système à {roof_panels} panneaux : environ {min(share, 100):.0f} % "
                            f"de la consommation couverte, au lieu de {free[-1].option.panels} panneaux sans limite.")
    prosol = reference.prosol()
    kit = kit_category(yearly, prosol)
    for name, o in zip(SIZE_NAMES[len(offers)], offers):
        note = ""
        if kit and o.subsidy_dt == 0:
            note = (f"Ce foyer ({yearly:,.0f} kWh par an) peut avoir le kit PROSOL Elec Économique : plus de "
                    f"{kit['kwp_min'] * 1000:.0f} Wc et jusqu'à {kit['kwp_max'] * 1000:.0f} Wc. Ce système n'a pas "
                    "cette taille, donc pas de subvention.").replace(",", " ")
        elif yearly < prosol["programs"][0]["annual_kwh_min"]:
            note = ("Moins de 1 200 kWh par an : ce foyer relève du PROSOL Elec Social (installation gratuite, "
                    "à confirmer). Aucune subvention n'est comptée dans ce devis.")
        out["options"].append({
            "name": name,
            "kpis": [kpi("Économie", f"{o.monthly_savings_dt:.0f} DT / mois", ""),
                     kpi("Rentabilisé en", f"{o.payback_years:.0f} ans", "")],
            "system": f"{o.option.panels} panneaux · {o.option.kwp:.2f} kWc".replace(".", ","),
            "price": f"Prix {format_dt_round(o.price_dt)} − subvention {format_dt_round(o.subsidy_dt)} = ",
            "net": format_dt_round(o.net_price_dt), "note": note})
    return out


def sent_bill(conn, customer_id: int):
    """The last bill photo the customer sent from their space (PDFs are not read)."""
    sent = [d for d in repo.list_documents(conn, customer_id) if d["type"] == "steg_bill" and d["file_path"]
            and Path(d["file_path"]).is_file() and Path(d["file_path"]).suffix.lower() != ".pdf"]
    return sent[-1] if sent else None


def read(conn, data: bytes, unreadable: str, failed: str) -> dict:
    if not is_image(data):
        raise HTTPException(400, "Envoyez une photo de la facture (JPG, PNG ou WEBP).")
    try:
        return offer_view(conn, read_bill(data))
    except UnreadableImageError:
        raise HTTPException(400, unreadable)
    except SolarPilotError:                           # LLMError and the other AI failures
        raise HTTPException(503, failed)


@app.get("/api/offer/start")
def offer_start(request: Request, customer: int | None = None, conn=DB):
    member(request, conn)
    out = {"customer": None, "sent_bill": None, "roof": None, "empty": offer_view(conn, BillData.empty())}
    if customer is not None:
        c = find_customer(conn, customer)
        sent = sent_bill(conn, c.id)
        roofs = [d["id"] for d in repo.list_documents(conn, c.id) if d["type"] == "roof_360" and d["file_path"]]
        out |= {"customer": {"id": c.id, "name": c.name, "phone": c.phone}, "sent_bill": sent["id"] if sent else None,
                "roof": roofs[-1] if roofs else None}
    return out


@app.post("/api/offer/read")
def offer_read(request: Request, photo: UploadFile | None = File(None), conn=DB):
    member(request, conn)
    if photo is None:
        raise HTTPException(400, "Choisissez la photo de la facture.")
    return read(conn, read_upload(photo), "Ce n'est pas une facture STEG lisible. Reprenez la photo, bien à plat.",
                "Lecture impossible pour le moment. Saisissez la consommation à la main.")


class CustomerRef(BaseModel):
    customer_id: int


@app.post("/api/offer/read-sent")
def offer_read_sent(body: CustomerRef, request: Request, conn=DB):
    member(request, conn)
    sent = sent_bill(conn, find_customer(conn, body.customer_id).id)
    if sent is None:
        raise HTTPException(404, "Aucune facture envoyée par ce client.")
    return read(conn, Path(sent["file_path"]).read_bytes(),
                "Cette photo n'est pas lisible. Tapez les chiffres de la facture.",
                "Lecture impossible pour le moment. Tapez les chiffres de la facture.")


class BillEdit(BaseModel):
    kwh: float = Field(ge=0, le=10_000_000)
    months: int = Field(ge=1, le=12)
    kva: int = Field(0, ge=0, le=30)
    end: date


class Preview(BaseModel):
    bill: BillIn
    edit: BillEdit
    roof_panels: int | None = Field(None, ge=1, le=200)


@app.post("/api/offer/preview")
def offer_preview(body: Preview, request: Request, conn=DB):
    """The values typed or corrected by the installer: the reading is trusted no more."""
    member(request, conn)
    if body.edit.kwh <= 0:
        raise HTTPException(400, "Entrez la consommation en kWh.")
    bill, e = bill_in(body.bill), body.edit
    bill.electricity_kwh.value, bill.electricity_kwh.uncertain = float(e.kwh), False
    bill.amount_to_pay_dt.uncertain = False
    bill.months.value = e.months
    bill.power_kva.value = float(e.kva) or None
    bill.period_end.value = e.end.isoformat()
    bill.period_start.value = (e.end - timedelta(days=round(e.months * 30.4))).isoformat()
    return offer_view(conn, bill, body.roof_panels)


@app.post("/api/offer/roof")
def offer_roof(request: Request, photo: UploadFile | None = File(None), customer_id: int | None = Form(None),
               document_id: int | None = Form(None), conn=DB):
    """The AI reads the roof from its 360° photo: a new photo, or the one already in the customer's file."""
    member(request, conn)
    if photo is not None:
        data = read_upload(photo, MAX_360_BYTES)
    else:
        docs = {d["id"]: d for d in repo.list_documents(conn, find_customer(conn, customer_id or 0).id)}
        d = docs.get(document_id or 0)
        if not d or d["type"] != "roof_360" or not d["file_path"] or not Path(d["file_path"]).is_file():
            raise HTTPException(404, "Photo du toit introuvable.")
        data = Path(d["file_path"]).read_bytes()
    if not (is_image(data) and is_360(data)):
        raise HTTPException(400, "Ce n'est pas une photo 360° : elle doit être deux fois plus large que haute.")
    if not repo.use_quota(conn, "roof_check", DAILY_LIMITS["roof_check"]):
        raise HTTPException(429, "Beaucoup de toits analysés aujourd'hui. Entrez le nombre de panneaux à la main.")
    try:
        return read_roof(data, repo.get_settings(conn).panel_watt)
    except UnreadableImageError as exc:
        raise HTTPException(400, str(exc))
    except SolarPilotError:
        raise HTTPException(503, "Analyse impossible pour le moment. Entrez le nombre de panneaux à la main.")


class NewOffer(BaseModel):
    bill: BillIn
    choice: int = Field(ge=0, le=2)
    name: str = Field(max_length=80)
    phone: str = Field("", max_length=20)
    customer_id: int | None = None
    roof_panels: int | None = Field(None, ge=1, le=200)


@app.post("/api/offers")
def create_offer(body: NewOffer, request: Request, conn=DB):
    me = member(request, conn)
    settings = repo.get_settings(conn)
    name, phone = body.name.strip(), body.phone.strip()
    if not name:
        raise HTTPException(400, "Entrez le nom du client.")
    bill = bill_in(body.bill)
    try:
        usage, offers = build_offers(bill, settings, body.roof_panels)
    except SolarPilotError as exc:
        raise HTTPException(400, str(exc))
    if body.choice >= len(offers):
        raise HTTPException(400, "Choisissez une taille.")
    existing = find_customer(conn, body.customer_id) if body.customer_id is not None else None
    # the same person twice (same phone, same bill or same name) keeps one file
    customer = existing or repo.find_customer(conn, phone, bill.steg_ref.value or "", name)
    merged = customer is not None and existing is None
    if customer:
        customer.name, customer.phone = name, phone or customer.phone
        customer.address = customer.address or (bill.address.value or "")
        customer.steg_ref = customer.steg_ref or (bill.steg_ref.value or "")
        repo.save_customer(conn, customer)
        if customer.status == "contact":
            repo.update_status(conn, customer.id, "offer_sent")
    else:
        customer = Customer(id=None, name=name, phone=phone, address=bill.address.value or "",
                            steg_ref=bill.steg_ref.value or "", region=settings.region, status="offer_sent",
                            source="Visite", salesperson=me.name)
        repo.save_customer(conn, customer)
    best = offers[body.choice]
    pdf = build_offer_pdf(customer, usage, offers, settings, body.choice)
    offer_id = repo.save_offer(conn, customer.id, bill, usage, best, str(pdf))
    # publish first: only then does the WhatsApp message carry the space link
    whatsapp = {state: wa_link(customer.phone, offer_message(customer, best, settings, state == "published"))
                for state in ("draft", "published")} if customer.phone else None
    return {"customer_id": customer.id, "name": customer.name, "offer_id": offer_id, "merged": merged,
            "whatsapp": whatsapp}


# ---------- dashboard ----------

def _delta(now: float, before: float, money: bool = False) -> tuple[str, str]:
    """Signed difference with the period before, and its direction (more is better here)."""
    diff = now - before
    if abs(diff) < 0.5:
        return "Comme avant", "flat"
    size = format_dt_round(abs(diff)) if money else f"{abs(diff):.0f}"
    return f"{'+' if diff > 0 else '−'}{size} par rapport à avant", "up" if diff > 0 else "down"


@app.get("/api/dashboard")
def dashboard(request: Request, days: int = 30, conn=DB):
    me = member(request, conn)
    if days not in PERIOD_TEXT:
        raise HTTPException(400, "Période inconnue.")
    who = None if me.is_owner else me.name
    period = metrics.Period(days, datetime.now())
    now, before = metrics.activity(conn, period, who), metrics.activity(conn, period.before(), who)
    signed_delta, signed_kind = _delta(now.signed, before.signed)
    rate = f"{100 * now.signed / now.offers:.0f} %" if now.offers else "—"
    offers_n, offers_dt = metrics.at_stage(conn, "offer_sent", who)
    installed_n, installed_dt = metrics.at_stage(conn, "installed", who)
    return {
        "kpis": [kpi("Nouveaux contacts", str(now.contacts), *_delta(now.contacts, before.contacts)),
                 kpi("Devis faits", str(now.offers), *_delta(now.offers, before.offers)),
                 kpi("Signés", str(now.signed), f"{rate} des devis\n{signed_delta}", signed_kind),
                 kpi("Montant signé", format_dt_round(now.signed_amount),
                     *_delta(now.signed_amount, before.signed_amount, True))],
        "caption": PERIOD_TEXT[days] + ("" if who is None else " Vos clients seulement."),
        "pipeline": [[STATUS_LABELS[key], n] for key, n in metrics.pipeline(conn, who)],
        "waiting": f"Devis en attente de réponse : {offers_n} · {format_dt_round(offers_dt)}\n"
                   f"Installés, pas encore payés : {installed_n} · {format_dt_round(installed_dt)}",
        "stuck": [{"title": f"{STUCK_TEXT[key]} depuis plus de {limit} j · {len(people)}",
                   "rows": [row(c, f"Depuis {days_since(c.stage_since)} j · {c.salesperson or 'non attribué'}")
                            for c in people]}
                  for key, limit, people in metrics.stuck(conn, who) if people],
        "sources": [[s or "Non renseignée", a.contacts, a.offers, a.signed] for s, a in metrics.by_source(conn, period, who)],
        "losses": [[reason, n] for reason, n in metrics.losses(conn, period, who)],
        "team": [[n or "Non attribué", a.contacts, a.offers, a.signed, format_dt_round(a.signed_amount)]
                 for n, a in metrics.by_salesperson(conn, period)] if who is None else [],
        "delays": [[f"{STATUS_LABELS[a]} → {STATUS_LABELS[b]}", f"{avg:.0f}", n]
                   for a, b, avg, n in metrics.delays(conn, who) if avg is not None],
    }


# ---------- settings: the responsable sees 4 tabs, a salesperson only their own account ----------

@app.get("/api/settings")
def settings_view(request: Request, conn=DB):
    me = member(request, conn)
    out = {"me": {"name": me.name, "role": repo.ROLES[me.role], "is_owner": me.is_owner}}
    if not me.is_owner:
        return out
    s = repo.get_settings(conn)
    logo = Path(s.logo_path) if s.logo_path else None
    return {**out,
            "company": {"company_name": s.company_name, "phone": s.phone, "advisor_name": s.advisor_name,
                        "price_per_kwp_dt": s.price_per_kwp_dt, "margin": round(s.margin * 100, 2),
                        "panel_watt": s.panel_watt, "region": s.region, "ai_document_check": s.ai_document_check},
            "regions": list(reference.solar()["regions"]),
            "logo": f"/api/settings/logo?v={int(logo.stat().st_mtime)}" if logo and logo.is_file() else None,
            "yield_text": f"Production solaire utilisée : {reference.yield_for_region(s.region):.0f} kWh par kWc "
                          f"et par an ({s.region}).",
            "retention_text": f"Chaque jour, les documents des dossiers terminés (payés ou perdus) depuis plus de "
                              f"{DOCUMENT_RETENTION_DAYS} jours et les anciennes lectures de l'IA sont supprimés. "
                              "Moins de données gardées, moins de risques.",
            "site": {"url": network.site_url(), "site_color": s.site_color, "site_color2": s.site_color2,
                     "site_years": s.site_years, "site_tagline": s.site_tagline, "site_about": s.site_about,
                     "site_steps": s.site_steps, "site_services": s.site_services, "site_zone": s.site_zone,
                     "photos": len(s.site_photos)},
            "max_photos": MAX_SITE_PHOTOS,
            "team": [{"id": m.id, "name": m.name, "role": repo.ROLES[m.role], "active": m.active, "me": m.id == me.id}
                     for m in repo.list_members(conn)],
            "roles": [{"key": k, "label": v} for k, v in repo.ROLES.items()]}


def save_settings(conn, **changes) -> dict:
    repo.save_settings(conn, Settings(**(asdict(repo.get_settings(conn)) | changes)))
    return {"notice": "C'est enregistré."}


def image_suffix(filename: str | None) -> str:
    return ".png" if (filename or "").lower().endswith(".png") else ".jpg"


def checked_image(upload: UploadFile) -> bytes:
    """An image shown to every visitor (logo, website photos): readable and not too heavy."""
    data = upload.file.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES or not is_image(data):
        raise HTTPException(400, f"Image illisible ou trop lourde ({MAX_MB} Mo maximum) : {upload.filename}. "
                                 "Rien n'a été enregistré.")
    return data


@app.post("/api/settings/company")
def save_company(request: Request, company_name: str = Form("", max_length=80), phone: str = Form("", max_length=20),
                 advisor_name: str = Form("", max_length=80), price_per_kwp_dt: float = Form(ge=500, le=100_000),
                 margin: float = Form(ge=0, le=100), panel_watt: int = Form(ge=100, le=800), region: str = Form(""),
                 ai_document_check: bool = Form(False), logo: UploadFile | None = File(None), conn=DB):
    owner(request, conn)
    if region not in reference.solar()["regions"]:
        raise HTTPException(400, "Choisissez le gouvernorat.")
    changes = {}
    if logo is not None:
        data = checked_image(logo)
        path = config.UPLOADS_DIR / f"logo_{DEFAULT_COMPANY_ID}{image_suffix(logo.filename)}"
        path.write_bytes(data)
        changes["logo_path"] = str(path)
    return save_settings(conn, company_name=company_name.strip() or repo.get_settings(conn).company_name,
                         phone=phone.strip(), advisor_name=advisor_name.strip(), region=region,
                         panel_watt=panel_watt, price_per_kwp_dt=price_per_kwp_dt, margin=margin / 100,
                         ai_document_check=ai_document_check, **changes)


@app.get("/api/settings/logo")
def settings_logo(request: Request, conn=DB):
    member(request, conn)
    return send_file(repo.get_settings(conn).logo_path)


COLOR = r"^#[0-9A-Fa-f]{6}$"


@app.post("/api/settings/site")
def save_site(request: Request, site_color: str = Form(pattern=COLOR), site_color2: str = Form(pattern=COLOR),
              site_years: int = Form(0, ge=0, le=80), site_tagline: str = Form("", max_length=200),
              site_about: str = Form("", max_length=3000), site_steps: str = Form("", max_length=3000),
              site_services: str = Form("", max_length=3000), site_zone: str = Form("", max_length=300),
              photos: list[UploadFile] | None = File(None), conn=DB):
    owner(request, conn)
    changes = {}
    if photos:
        images = [(p.filename, checked_image(p)) for p in photos[:MAX_SITE_PHOTOS]]   # all checked before any change
        folder = config.UPLOADS_DIR / "site" / str(DEFAULT_COMPANY_ID)      # only this storage folder's photos
        folder.mkdir(parents=True, exist_ok=True)
        for old in folder.glob("*"):
            old.unlink()
        changes["site_photos"] = []
        for i, (filename, data) in enumerate(images, start=1):
            path = folder / f"photo_{i}_{int(time.time())}{image_suffix(filename)}"
            path.write_bytes(data)
            changes["site_photos"].append(str(path))
    return save_settings(conn, site_tagline=site_tagline.strip(), site_about=site_about.strip(),
                         site_zone=site_zone.strip(), site_color=site_color, site_color2=site_color2,
                         site_years=site_years, site_steps=site_steps.strip(), site_services=site_services.strip(),
                         **changes)


@app.post("/api/settings/purge")
def purge(request: Request, conn=DB):
    owner(request, conn)
    return {"notice": f"{purge_old_data(conn, DOCUMENT_RETENTION_DAYS)} fichier(s) supprimé(s)."}


class NewMember(BaseModel):
    name: str = Field(max_length=80)
    role: Literal["owner", "sales"]
    password: str = Field(max_length=200)


class Password(BaseModel):
    password: str = Field(max_length=200)


class Active(BaseModel):
    active: bool


@app.post("/api/team")
def add_member(body: NewMember, request: Request, conn=DB):
    owner(request, conn)
    try:
        added = repo.add_member(conn, body.name, body.role, body.password)
    except ValueError as exc:                         # empty name, name already used, short password
        raise HTTPException(400, str(exc))
    return {"notice": f"{added.name} peut maintenant se connecter."}


def other_member(request: Request, conn, member_id: int) -> Member:
    """Someone else in the team: one's own password is changed in "Compte"."""
    me = owner(request, conn)
    target = repo.get_member(conn, member_id)
    if target is None:
        raise HTTPException(404, "Personne introuvable.")
    if target.id == me.id:
        raise HTTPException(400, "Votre propre compte se règle dans « Compte ».")
    return target


@app.post("/api/team/{member_id}/password")
def reset_password(member_id: int, body: Password, request: Request, conn=DB):
    target = other_member(request, conn, member_id)
    try:
        repo.set_member_password(conn, target.id, body.password)     # their open sessions close
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    return {"notice": f"Nouveau mot de passe pour {target.name}. Donnez-le-lui en personne."}


@app.post("/api/team/{member_id}/active")
def set_active(member_id: int, body: Active, request: Request, conn=DB):
    target = other_member(request, conn, member_id)
    try:
        repo.set_member_active(conn, target.id, body.active)        # the last responsable stays active
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    return {"notice": f"{target.name} peut se reconnecter." if body.active else f"{target.name} ne peut plus se connecter."}


class NewPassword(BaseModel):
    current: str = Field(max_length=200)
    new: str = Field(max_length=200)


@app.post("/api/account/password")
def change_password(body: NewPassword, request: Request, conn=DB):
    me = member(request, conn)
    if repo.login(conn, me.id, body.current) is None:
        time.sleep(1)
        raise HTTPException(400, "Mot de passe actuel incorrect.")
    try:
        repo.set_member_password(conn, me.id, body.new)
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    # this session stays open, the others close
    _sessions[request.cookies.get(TEAM_COOKIE, "")]["stamp"] = repo.get_member(conn, me.id).password_stamp
    return {"notice": "Mot de passe changé."}


# ---------- customer space (private link + 4-digit code) ----------

def space(conn, token: str) -> tuple[Customer, Settings]:
    repo.set_actor("")                     # public page: actions here are the customer's
    c = repo.get_customer_by_token(conn, token)
    if c is None:
        raise HTTPException(404, "Ce lien ne fonctionne pas. Demandez un nouveau lien à votre installateur.")
    return c, repo.get_settings(conn, c.company_id)


def is_open(request: Request, c: Customer) -> bool:
    if not space_code(c):                  # no phone: the private link alone opens it, as before
        return True
    s = _sessions.get(request.cookies.get(SPACE_COOKIE, ""))
    return bool(s and s.get("customer_id") == c.id and time.time() - s["at"] < SESSION_HOURS * 3600)


def opened(request: Request, conn, token: str) -> tuple[Customer, Settings, str]:
    c, settings = space(conn, token)
    if not is_open(request, c):
        raise HTTPException(401, "Entrez votre code d'accès.")
    return c, settings, settings.advisor_name or settings.company_name


def space_view(conn, c: Customer, settings: Settings, advisor: str) -> dict:
    """Only this customer's own project: never notes, history or other customers."""
    offer = repo.latest_offer(conn, c.id, published_only=True)          # the devis the customer can see
    out: dict = {"first_name": first_name(c.name), "status": c.status}
    if c.status == "lost":
        out["step"] = {"lost": True, "text": stages.LOST.customer_text}
    else:
        position, total = stages.progress(c.status)
        step = stages.STAGES[position - 1]
        after = stages.STAGES[position] if position < total else None
        label, text, who = step.label_for_customer, step.customer_text, step.depends_on
        if c.status == "offer_sent" and not offer:      # devis made but not published: nothing to read yet
            label, who = "Étude en préparation", "installateur"
            text = f"Votre étude complète est en préparation : {advisor} vous prévient dès qu'elle est prête."
        out["step"] = {"lost": False, "label": label, "text": text, "who": WHO.get(who, ""),
                       "position": position, "total": total, "after": after.label_for_customer if after else ""}

    if c.status in ("contact", "offer_sent"):
        files = {d["type"] for d in repo.list_documents(conn, c.id) if d["file_path"] and Path(d["file_path"]).is_file()}
        bill = None
        if "steg_bill" in files:
            estimate = c.lead_answers.get("estimate")
            bill = "Facture reçue." + (f" Estimation : entre {estimate[0]} et {estimate[1]} DT d'économie par mois."
                                       if estimate else "")
            if c.status == "contact" and not offer:
                bill += f" Votre étude complète est en préparation : {advisor} vous prévient dès qu'elle est prête."
        out["study_files"] = {"bill": bill, "roof": [{"label": label, "received": side in files}
                                                     for side, label in ROOF_SIDES.items()],
                              "roof_360": "roof_360" in files, "months": BILL_MONTHS,
                              "roof_choices": [{"key": k, "label": v} for k, v in ROOF_CHOICES.items()]}

    if c.status in stages.DOCUMENT_STAGES:
        status = repo.document_status(conn, c.id, REQUIRED_DOCS)
        missing = [d for d in CUSTOMER_DOCS if status[d] in ("missing", "rejected")]
        summary = (f"Il vous manque {len(missing)} papier{'s' if len(missing) > 1 else ''}." if missing
                   else "Tous vos papiers sont reçus et vérifiés. Merci !" if all(status[d] == "ok" for d in CUSTOMER_DOCS)
                   else "Tous vos papiers sont reçus. Votre conseiller les vérifie.")
        out["papers"] = {"summary": summary, "rows": [
            {"label": DOC_LABELS[d], "chip": chip(*PAPER_CHIPS[status[d]]),
             "hint": REDO if status[d] == "rejected" else CUSTOMER_HELP[d] if status[d] == "missing" else ""}
            for d in CUSTOMER_DOCS],
            "choices": [{"key": d, "label": DOC_LABELS[d]} for d in missing or CUSTOMER_DOCS]}

    if offer:
        kwh = json.loads(offer["usage_json"] or "[]")
        saving = offer["savings"] or 0
        tiles = []
        if kwh:
            bill_before = monthly_bill(kwh)
            tiles += [kpi("Facture avant", f"{bill_before:.0f} DT", "par mois, en moyenne"),
                      kpi("Facture après", f"{max(bill_before - saving, 0):.0f} DT", "par mois, environ")]
        tiles.append(kpi("Économie", f"{saving:.0f} DT", f"par mois · {format_dt_round(saving * 12)} par an"))
        if offer["price"]:
            subsidy = offer["subsidy"] or 0
            tiles.append(kpi("Prix", format_dt_round(offer["price"]),
                             f"subvention PROSOL {format_dt_round(subsidy)} · reste "
                             f"{format_dt_round(max(offer['price'] - subsidy, 0))}"))
        out["study"] = {"system": f"{offer['panels']} panneaux · {offer['kwp']:.2f} kWc".replace(".", ","),
                        "tiles": tiles, "has_pdf": bool(offer["pdf_path"]) and Path(offer["pdf_path"]).is_file(),
                        "can_accept": c.status == "offer_sent"}

    if c.status in ("installed", "paid"):
        before = json.loads(offer["bill_json"] or "{}").get("amount_to_pay_dt", {}).get("value") if offer else None
        now = repo.bill_after(conn, c.id)
        tiles = []
        if now is not None:
            tiles = [kpi("Maintenant", f"{now:.0f} DT", "votre dernière facture")]
            if before:
                tiles.insert(0, kpi("Avant", f"{float(before):.0f} DT", "facture du devis"))
                if float(before) > now:
                    tiles[1] = kpi("Maintenant", f"{now:.0f} DT", f"{float(before) - now:.0f} DT de moins")
        review = repo.get_review(conn, c.id)
        out["after"] = {
            "savings": tiles,
            "problems": [{"text": f"{p['kind']} · {day_month(p['created_at'])}", "details": p["text"],
                          "chip": chip("Réglé", "ok") if p["solved_at"] else chip("Reçu", "info")}
                         for p in repo.list_problems(conn, c.id)],
            "problem_kinds": PROBLEM_KINDS,
            "review": {"stars": review["stars"], "text": review["text"],
                       "chip": chip("Publié sur le site", "ok") if review["status"] == "shown" else chip("Envoyé", "info")}
            if review else None,
        }

    names = {"customer": "Vous", "agent": "Assistant"}
    out["messages"] = [{"mine": m["sender"] == "customer", "body": m["body"],
                        "meta": f"{names.get(m['sender'], advisor)} · {day_month(m['created_at'])}"}
                       for m in repo.list_messages(conn, c.id)]
    return out


@app.get("/api/space/{token}")
def space_page(token: str, request: Request, conn=DB):
    c, settings = space(conn, token)
    advisor = settings.advisor_name or settings.company_name
    out = {"company_name": settings.company_name, "advisor": advisor,
           "has_logo": bool(settings.logo_path) and Path(settings.logo_path).is_file(),
           "whatsapp": wa_link(settings.phone, f"Bonjour, je suis {c.name}.") if settings.phone else None}
    if not is_open(request, c):
        blocked = repo.quota_used(conn, f"space_code:{c.id}", c.company_id) >= DAILY_LIMITS["space_code"]
        return {**out, "locked": True, "blocked": blocked}
    return {**out, "locked": False, **space_view(conn, c, settings, advisor)}


class Code(BaseModel):
    code: str = Field(max_length=10)


@app.post("/api/space/{token}/code")
def space_code_check(token: str, body: Code, request: Request, response: Response, conn=DB):
    """The last 4 digits of the customer's phone; 5 wrong codes a day lock the link until tomorrow."""
    c, settings = space(conn, token)
    advisor = settings.advisor_name or settings.company_name
    attempts, limit = f"space_code:{c.id}", DAILY_LIMITS["space_code"]
    if repo.quota_used(conn, attempts, c.company_id) >= limit:
        raise HTTPException(429, f"Trop d'essais aujourd'hui. Réessayez demain ou écrivez à {advisor}.")
    if body.code.strip() == space_code(c):
        open_session(request, response, SPACE_COOKIE, customer_id=c.id)
        return {"ok": True}
    repo.use_quota(conn, attempts, limit, c.company_id)
    left = limit - repo.quota_used(conn, attempts, c.company_id)
    raise HTTPException(400, "Code incorrect." + (f" Encore {left} essai{'s' if left > 1 else ''} aujourd'hui."
                                                  if left > 0 else f" Réessayez demain ou écrivez à {advisor}."))


@app.get("/api/space/{token}/logo")
def space_logo(token: str, conn=DB):
    return send_file(space(conn, token)[1].logo_path)


@app.get("/api/space/{token}/offer.pdf")
def space_offer_pdf(token: str, request: Request, conn=DB):
    c, _, _ = opened(request, conn, token)
    offer = repo.latest_offer(conn, c.id, published_only=True)
    return send_file(offer["pdf_path"] if offer else None)


@app.post("/api/space/{token}/accept")
def space_accept(token: str, request: Request, conn=DB):
    c, _, advisor = opened(request, conn, token)
    if c.status != "offer_sent" or repo.latest_offer(conn, c.id, published_only=True) is None:
        raise HTTPException(400, "Ce devis ne peut plus être accepté ici.")
    repo.update_status(conn, c.id, "signed")
    repo.add_activity(conn, c.id, "info", "Devis accepté par le client dans son espace")
    repo.set_next_action(conn, c.id, "Devis accepté : préparer le contrat", date.today())
    return {"notice": f"Merci ! {advisor} vous contacte pour signer le contrat."}


@app.post("/api/space/{token}/question")
def space_question(token: str, body: Text, request: Request, conn=DB):
    """Simple questions are answered at once (rules + FAQ, no AI); the others go to the advisor."""
    c, settings, advisor = opened(request, conn, token)
    question = body.text.strip()
    if not question:
        raise HTTPException(400, "Écrivez votre question.")
    if not repo.use_quota(conn, f"space_question:{c.id}", DAILY_LIMITS["space_question"], c.company_id):
        raise HTTPException(429, f"Beaucoup de questions aujourd'hui. {advisor} vous répondra dès que possible.")
    doc_status = repo.document_status(conn, c.id, CUSTOMER_DOCS)
    missing = [DOC_LABELS[d] for d in CUSTOMER_DOCS if doc_status[d] in ("missing", "rejected")] \
        if c.status in stages.DOCUMENT_STAGES else []
    answer = agent.answer(question, settings, c, missing)
    repo.add_message(conn, c.id, "customer", question, needs_installer=answer.needs_installer)
    if answer.needs_installer:
        return {"notice": f"Question envoyée. {advisor} vous répond bientôt."}
    repo.add_message(conn, c.id, "agent", answer.text)
    return {"notice": ""}


@app.get("/api/space/{token}/roof360")
def space_roof360(token: str, request: Request, conn=DB):
    c, _, _ = opened(request, conn, token)
    found = [d for d in repo.list_documents(conn, c.id) if d["type"] == "roof_360" and d["file_path"]]
    return pano(found[-1]["file_path"] if found else None)


@app.post("/api/space/{token}/bill")
def space_bill(token: str, request: Request, photo: UploadFile | None = File(None),
               amount: float | None = Form(None, ge=0, le=100_000), months: int = Form(2), conn=DB):
    """The bill photo and the amount typed next to it: the installer prepares the study, the customer sees
    an estimate of the savings at once (no AI: the amount alone)."""
    c, settings, advisor = opened(request, conn, token)
    if c.status not in ("contact", "offer_sent"):
        raise HTTPException(400, "Votre étude est déjà faite.")
    if photo is None or not amount:
        raise HTTPException(400, "Ajoutez la photo et le montant de la facture.")
    if months not in BILL_MONTHS:
        raise HTTPException(400, "Choisissez le nombre de mois.")
    path = receive(conn, c, "steg_bill", photo.filename or "", read_upload(photo))
    repo.save_document(conn, c.id, DocumentCheck("steg_bill", "warning", "envoyée depuis l'espace client"),
                       str(path), sent_by="customer")
    repo.add_activity(conn, c.id, "document", "Facture envoyée depuis l'espace client")
    try:
        low, high, yearly_kwh = savings_range(bill_from_amount(amount, months, before_taxes=True), settings)
    except SolarPilotError:
        low = None
    message = "Facture reçue. Merci !"
    if low is not None:
        c.lead_answers = {**c.lead_answers, "estimate": [low, high]}
        repo.save_customer(conn, c)
        repo.add_note(conn, c.id, f"Estimation vue dans l'espace client : {low} à {high} DT d'économie par mois "
                                  f"({yearly_kwh:,.0f} kWh par an)".replace(",", " "))
        message += f" Estimation : entre {low} et {high} DT d'économie par mois."
    if not repo.latest_offer(conn, c.id) and not c.next_action:          # never replace a planned reminder
        repo.set_next_action(conn, c.id, "Étude à préparer : facture reçue", date.today())
    return {"notice": message + f" {advisor} prépare votre étude complète."}


@app.post("/api/space/{token}/roof")
def space_roof(token: str, request: Request, kind: str = Form(""), photo: UploadFile | None = File(None), conn=DB):
    c, _, _ = opened(request, conn, token)
    if c.status not in ("contact", "offer_sent") or kind not in ROOF_CHOICES:
        raise HTTPException(400, "Choisissez quelle photo du toit vous envoyez.")
    if photo is None:
        raise HTTPException(400, "Choisissez une photo.")
    max_bytes = MAX_360_BYTES if kind == "roof_360" else MAX_BYTES
    data = read_upload(photo, max_bytes)
    if not is_image(data):
        raise HTTPException(400, "Envoyez une photo (JPG, PNG ou WEBP).")
    if kind == "roof_360" and not is_360(data):
        raise HTTPException(400, "Ce n'est pas une photo 360° : elle doit être deux fois plus large que haute. "
                                 "Envoyez-la plutôt comme photo d'un côté.")
    path = receive(conn, c, kind, photo.filename or "", data, check_blur=False, max_bytes=max_bytes)
    repo.save_document(conn, c.id, DocumentCheck(kind, "ok", "envoyée par le client"), str(path), sent_by="customer")
    repo.add_activity(conn, c.id, "document", f"Photo reçue : {DOC_LABELS[kind]}")
    return {"notice": "Photo reçue. Merci !"}


@app.post("/api/space/{token}/paper")
def space_paper(token: str, request: Request, doc_type: str = Form(""), file: UploadFile | None = File(None),
                conn=DB):
    """A paper for the STEG file. With the AI check on, a clearly wrong paper is refused at once."""
    c, settings, _ = opened(request, conn, token)
    if c.status not in stages.DOCUMENT_STAGES or doc_type not in CUSTOMER_DOCS:
        raise HTTPException(400, "Choisissez le papier que vous envoyez.")
    if file is None:
        raise HTTPException(400, "Choisissez une photo ou un PDF.")
    path = receive(conn, c, doc_type, file.filename or "", read_upload(file))
    check = DocumentCheck(doc_type, "warning", "à vérifier")
    if settings.ai_document_check and repo.use_quota(conn, "document_check", DAILY_LIMITS["document_check"],
                                                     c.company_id):
        try:
            check = check_document(path.read_bytes(), doc_type, c.name)
        except (LLMError, UnreadableImageError):
            pass                                      # the advisor checks it by hand
    repo.save_document(conn, c.id, check, str(path), sent_by="customer")
    if check.status == "rejected":
        return {"notice": f"{DOC_LABELS[doc_type]} à refaire : {customer_reason(check)}. Merci d'en envoyer un autre.",
                "kind": "bad"}
    return {"notice": "Papier reçu. Merci ! Votre conseiller le vérifie."}


@app.post("/api/space/{token}/bill-after")
def space_bill_after(token: str, request: Request, amount: float | None = Form(None, ge=0, le=100_000),
                     photo: UploadFile | None = File(None), conn=DB):
    c, _, _ = opened(request, conn, token)
    if c.status not in ("installed", "paid"):
        raise HTTPException(400, "Pas encore installé.")
    if amount is None:
        raise HTTPException(400, "Entrez le montant de la facture.")
    if photo is not None:                             # a refused photo saves nothing
        path = receive(conn, c, "steg_bill", photo.filename or "", read_upload(photo))
        repo.save_document(conn, c.id, DocumentCheck("steg_bill", "ok", "facture après installation"), str(path),
                           sent_by="customer")
    repo.save_bill_after(conn, c.id, amount)
    return {"notice": "Facture enregistrée. Merci !"}


@app.post("/api/space/{token}/problem")
def space_problem(token: str, request: Request, kind: str = Form(""), text: str = Form("", max_length=500),
                  photo: UploadFile | None = File(None), conn=DB):
    c, _, advisor = opened(request, conn, token)
    if kind not in PROBLEM_KINDS or not text.strip():
        raise HTTPException(400, "Décrivez le problème en quelques mots.")
    if not repo.use_quota(conn, f"space_problem:{c.id}", DAILY_LIMITS["space_problem"], c.company_id):
        raise HTTPException(429, f"Beaucoup de signalements aujourd'hui. Écrivez à {advisor} sur WhatsApp.")
    # a photo of a fault is not a paper: no blur check
    path = receive(conn, c, "problem", photo.filename or "", read_upload(photo), check_blur=False) if photo else None
    repo.add_problem(conn, c.id, kind, text.strip(), str(path) if path else None)
    return {"notice": f"Problème signalé. {advisor} vous contacte."}


class ReviewIn(BaseModel):
    stars: int = Field(ge=1, le=5)
    text: str = Field("", max_length=300)


@app.post("/api/space/{token}/review")
def space_review(token: str, body: ReviewIn, request: Request, conn=DB):
    c, _, _ = opened(request, conn, token)
    if not repo.use_quota(conn, f"space_review:{c.id}", DAILY_LIMITS["space_review"], c.company_id):
        raise HTTPException(429, "Vous avez déjà envoyé plusieurs avis aujourd'hui. Réessayez demain.")
    repo.save_review(conn, c.id, body.stars, body.text.strip())
    return {"notice": "Merci pour votre avis !"}


class Referral(BaseModel):
    name: str = Field(max_length=80)
    phone: str = Field(max_length=20)
    agreed: bool


@app.post("/api/space/{token}/referral")
def space_referral(token: str, body: Referral, request: Request, conn=DB):
    c, settings, advisor = opened(request, conn, token)
    if not body.name.strip() or sum(ch.isdigit() for ch in body.phone) < 8:
        raise HTTPException(400, "Entrez le nom de votre voisin et son numéro (8 chiffres).")
    if not body.agreed:
        raise HTTPException(400, "Cochez la case : votre voisin doit être d'accord pour être appelé.")
    if not repo.use_quota(conn, f"space_referral:{c.id}", DAILY_LIMITS["space_referral"], c.company_id):
        raise HTTPException(429, "Beaucoup de recommandations aujourd'hui. Réessayez demain.")
    lead = repo.create_lead(conn, body.name.strip(), body.phone.strip(), {}, None, settings.region,
                            company_id=c.company_id, source="Recommandation")
    repo.add_activity(conn, lead.id, "info", f"Recommandé par {c.name}")
    repo.add_activity(conn, c.id, "info", f"A recommandé {lead.name}")
    return {"notice": f"Merci ! {advisor} appellera votre voisin."}


# ---------- the React screens, once built (npm run build): one address for everything ----------

DIST = config.ROOT_DIR / "web" / "dist"


@app.get("/{path:path}", include_in_schema=False)
def screens(path: str):
    if path.startswith("api/") or not (DIST / "index.html").is_file():
        raise HTTPException(404, "Introuvable.")
    file = (DIST / path).resolve()
    if path and file.is_file() and DIST.resolve() in file.parents:      # never a file outside dist/
        return FileResponse(file)
    return FileResponse(DIST / "index.html")                              # React picks the screen from the URL
