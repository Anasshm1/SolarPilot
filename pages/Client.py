"""Customer space: what the customer sees with their private link (/Client?t=<token>).

Shows only this customer's own project. Never shows internal notes, history or other customers.
The link opens with a code (the last 4 digits of the customer's phone), so a forwarded link alone
does not show their papers. Branded with the installer's name and logo; SolarPilot stays in the footer.
"""
import json
from datetime import date
from pathlib import Path

import streamlit as st

from solarpilot.ai import agent
from solarpilot.ai.paperwork import check_document, customer_reason
from solarpilot.config import DAILY_LIMITS
from solarpilot.core.documents import CUSTOMER_DOCS, CUSTOMER_HELP, DOC_LABELS, REQUIRED_DOCS, ROOF_360, ROOF_SIDES
from solarpilot.core import stages
from solarpilot.core.offer import bill_from_amount, monthly_bill, savings_range
from solarpilot.db import repositories as repo
from solarpilot.errors import LLMError, SolarPilotError, UnreadableImageError
from solarpilot.files import MAX_360_BYTES, MAX_BYTES, is_360, photo_problem, save_upload
from solarpilot.formatting import first_name, format_dt_round
from solarpilot.models import DocumentCheck
from solarpilot.output.whatsapp import space_code, wa_link
from solarpilot.ui import state, theme
from solarpilot.ui.components import pano

PAPER_CHIPS = {"ok": ("Reçu et vérifié", "ok"), "warning": ("En vérification", "info"),
               "rejected": ("À refaire", "bad"), "missing": ("À envoyer", "neutral")}
WHO = {"vous": "À vous de jouer.", "installateur": "C'est à nous : rien à faire pour vous pour l'instant.",
       "STEG": "C'est à la STEG : nous suivons le dossier pour vous."}
REDO = "Photo floue ou incomplète. Envoyez une photo nette du papier entier."
FILE_TYPES = ["jpg", "jpeg", "png", "webp", "pdf"]
PHOTO_TYPES = ["jpg", "jpeg", "png", "webp"]
ROOF_CHOICES = {ROOF_360: "Photo 360° (recommandée)", "roof_front": "Côté devant", "roof_back": "Côté derrière",
                "roof_left": "Côté gauche", "roof_right": "Côté droit"}
PROBLEM_KINDS = ["Panneaux", "Onduleur", "Compteur / STEG", "Autre"]

conn = state.db()
repo.set_actor("")                     # public page: actions here are the customer's
c = repo.get_customer_by_token(conn, st.query_params.get("t", ""))
settings = repo.get_settings(conn, c.company_id) if c else None
logo = settings.logo_path if settings and settings.logo_path and Path(settings.logo_path).exists() else None
st.set_page_config(page_title=f"Mon projet solaire · {settings.company_name}" if c else "Mon projet solaire",
                   page_icon=logo or "☀️", layout="centered")
theme.apply()


def footer() -> None:
    theme.show('<div class="sp-muted" style="text-align:center;margin-top:2.5rem;font-size:.8rem">'
               'Propulsé par SolarPilot</div>')


def whatsapp_button() -> None:
    if settings.phone:
        st.link_button(f"Écrire à {advisor} sur WhatsApp", wa_link(settings.phone, f"Bonjour, je suis {c.name}."),
                       use_container_width=True)


def receive_file(kind: str, upload, check_blur: bool = True, max_bytes: int = MAX_BYTES) -> Path | None:
    """The checks every file from the customer goes through: a usable photo, the day's limit, type and size.
    Shows why a file is refused and returns None."""
    if problem := photo_problem(upload.getvalue(), upload.name, check_blur=check_blur):
        st.error(problem)
    elif not repo.use_quota(conn, f"space_upload:{c.id}", DAILY_LIMITS["space_upload"], c.company_id):
        st.error("Beaucoup de fichiers envoyés aujourd'hui. Réessayez demain.")
    else:
        try:
            return save_upload(c.company_id, c.id, kind, upload.name, upload.getvalue(), max_bytes)
        except ValueError as exc:
            st.error(str(exc))
    return None


if c is None:
    st.title("Ce lien ne marche pas")
    st.write("Ce lien ne fonctionne pas. Demandez un nouveau lien à votre installateur.")
    st.stop()

advisor = settings.advisor_name or settings.company_name

# ---------- header: the installer's brand ----------
if logo:
    st.image(logo, width=70)
theme.show(f'<div class="sp-brand">{theme.esc(settings.company_name)}</div>')

# ---------- access code: the last 4 digits of the phone ----------
code = space_code(c)
if code and st.session_state.get("space_open") != c.id:
    attempts = f"space_code:{c.id}"
    theme.show('<div style="margin:.4rem 0 .6rem">Pour protéger vos papiers, entrez votre code d\'accès.</div>')
    if repo.quota_used(conn, attempts, c.company_id) >= DAILY_LIMITS["space_code"]:
        st.error(f"Trop d'essais aujourd'hui. Réessayez demain ou écrivez à {advisor}.")
    else:
        with st.form("code"):
            typed = st.text_input("Code d'accès", max_chars=4, placeholder="4 chiffres")
            st.caption("Les 4 derniers chiffres de votre numéro de téléphone.")
            if st.form_submit_button("Ouvrir mon espace", type="primary", use_container_width=True):
                if typed.strip() == code:
                    st.session_state["space_open"] = c.id
                    st.rerun()
                repo.use_quota(conn, attempts, DAILY_LIMITS["space_code"], c.company_id)
                left = DAILY_LIMITS["space_code"] - repo.quota_used(conn, attempts, c.company_id)
                st.error("Code incorrect." + (f" Encore {left} essai{'s' if left > 1 else ''} aujourd'hui."
                                              if left > 0 else f" Réessayez demain ou écrivez à {advisor}."))
    whatsapp_button()
    footer()
    st.stop()

theme.show(f'<div style="margin:.4rem 0 .2rem">Bonjour <b>{theme.esc(first_name(c.name))}</b>, '
           f'voici où en est votre projet solaire.</div>')
if notice := st.session_state.pop("notice_space", None):
    st.success(notice)

# ---------- my project: the step, what it means, who acts ----------
offer = repo.latest_offer(conn, c.id, published_only=True)          # the devis the customer can see
with st.container(border=True, key="card_step"):
    if c.status == "lost":
        theme.show(f'<div class="sp-head">{theme.chip("Projet arrêté")}</div>'
                   f'<div style="margin-top:.4rem">{theme.esc(stages.LOST.customer_text)}</div>')
    else:
        position, total = stages.progress(c.status)
        step = stages.STAGES[position - 1]
        after = stages.STAGES[position] if position < total else None
        label, text, who = step.label_for_customer, step.customer_text, step.depends_on
        if c.status == "offer_sent" and not offer:      # devis made but not published: nothing to read yet
            label, who = "Étude en préparation", "installateur"
            text = f"Votre étude complète est en préparation : {advisor} vous prévient dès qu'elle est prête."
        theme.show(f'<div class="sp-head"><b>{theme.esc(label)}</b>'
                   f'<span class="sp-muted sp-right">Étape {position} sur {total}</span></div>'
                   f'{theme.steps(position, total)}'
                   f'<div style="margin-top:.5rem">{theme.esc(text)}</div>'
                   + (f'<div style="margin-top:.3rem"><b>{WHO[who]}</b></div>' if who else "")
                   + (f'<div class="sp-muted">Ensuite : {theme.esc(after.label_for_customer)}</div>' if after else ""))

# ---------- my bill and my roof: what the installer needs for the study ----------
if c.status in ("contact", "offer_sent"):
    files = {d["type"]: d for d in repo.list_documents(conn, c.id)          # latest copy of each type
             if d["file_path"] and Path(d["file_path"]).exists()}
    theme.section("Ma facture et mon toit")
    if notice := st.session_state.pop("notice_bill_sent", None):
        st.success(notice)
    if "steg_bill" in files:
        estimate = c.lead_answers.get("estimate")
        text = "Facture reçue." + (f" Estimation : entre {estimate[0]} et {estimate[1]} DT d'économie par mois."
                                    if estimate else "")
        if c.status == "contact" and not offer:         # at "Devis envoyé" the step card already says it
            text += f" Votre étude complète est en préparation : {advisor} vous prévient dès qu'elle est prête."
        theme.show(f'<div class="sp-docs"><div class="sp-doc"><div>{theme.esc(text)}</div>'
                   f'{theme.chip("Reçue", "ok")}</div></div>')
    with st.expander("Envoyer une autre facture") if "steg_bill" in files else st.container():
        with st.form("bill", clear_on_submit=True):
            st.caption("Votre dernière facture STEG : la photo, et le montant écrit à côté de « TOTAL ÉLECTRICITÉ ».")
            bill_photo = st.file_uploader("Photo de la facture STEG", type=FILE_TYPES)
            b1, b2 = st.columns(2)
            amount = b1.number_input("Total électricité (DT)", min_value=0.0, max_value=100000.0, value=None,
                                     step=5.0, placeholder="Ex. : 92")
            months = b2.selectbox("Pour combien de mois ?", [2, 1, 3, 4, 6, 12])
            if st.form_submit_button("Envoyer ma facture", type="primary", use_container_width=True):
                if bill_photo is None or not amount:
                    st.error("Ajoutez la photo et le montant de la facture.")
                elif path := receive_file("steg_bill", bill_photo):
                    repo.save_document(conn, c.id, DocumentCheck("steg_bill", "warning", "envoyée depuis l'espace client"),
                                       str(path), sent_by="customer")
                    repo.add_activity(conn, c.id, "document", "Facture envoyée depuis l'espace client")
                    try:
                        low, high, yearly_kwh = savings_range(bill_from_amount(amount, months, before_taxes=True),
                                                              settings)
                    except SolarPilotError:
                        low = None
                    message = "Facture reçue. Merci !"
                    if low is not None:
                        c.lead_answers = {**c.lead_answers, "estimate": [low, high]}
                        repo.save_customer(conn, c)
                        repo.add_note(conn, c.id, f"Estimation vue dans l'espace client : {low} à {high} DT "
                                                  f"d'économie par mois ({yearly_kwh:,.0f} kWh par an)".replace(",", " "))
                        message += f" Estimation : entre {low} et {high} DT d'économie par mois."
                    if not repo.latest_offer(conn, c.id) and not c.next_action:   # never replace a planned reminder
                        repo.set_next_action(conn, c.id, "Étude à préparer : facture reçue", date.today())
                    state.put("notice_bill_sent", message + f" {advisor} prépare votre étude complète.")
                    st.rerun()

    theme.show('<div style="margin:1rem 0 .4rem"><b>Mon toit</b> <span class="sp-muted">· facultatif : '
               'cela évite parfois une visite</span></div>')
    if notice := st.session_state.pop("notice_roof", None):
        st.success(notice)
    if ROOF_360 in files:
        pano(files[ROOF_360]["file_path"])
    sides = "".join(f'<div class="sp-doc"><div>{ROOF_CHOICES[s]}</div>'
                    f'{theme.chip(*(("Reçue", "ok") if s in files else ("À envoyer", "neutral")))}</div>'
                    for s in ROOF_SIDES)
    theme.show(f'<div class="sp-docs">{sides}</div>')
    with st.container(key="roof_box"), st.form("roof", clear_on_submit=True):
        roof_kind = st.selectbox("Quelle photo ?", list(ROOF_CHOICES), format_func=ROOF_CHOICES.get)
        st.caption("Photo 360° : debout au milieu du toit, avec un appareil 360° ou le mode « Photo Sphere » "
                   "du téléphone. Côtés : depuis le milieu du toit, tourné vers chaque bord.")
        roof = st.file_uploader("Photo du toit", type=PHOTO_TYPES)
        if st.form_submit_button("Envoyer la photo", use_container_width=True):
            if roof is None:
                st.error("Choisissez une photo.")
            elif roof_kind == ROOF_360 and not is_360(roof.getvalue()):
                st.error("Ce n'est pas une photo 360° : elle doit être deux fois plus large que haute. "
                         "Envoyez-la plutôt comme photo d'un côté.")
            elif path := receive_file(roof_kind, roof, check_blur=False,
                                      max_bytes=MAX_360_BYTES if roof_kind == ROOF_360 else MAX_BYTES):
                repo.save_document(conn, c.id, DocumentCheck(roof_kind, "ok", "envoyée par le client"),
                                   str(path), sent_by="customer")
                repo.add_activity(conn, c.id, "document", f"Photo reçue : {DOC_LABELS[roof_kind]}")
                state.put("notice_roof", "Photo reçue. Merci !")
                st.rerun()

# ---------- my papers: one row per paper, its state, and what to do ----------
if c.status in stages.DOCUMENT_STAGES:
    status = repo.document_status(conn, c.id, REQUIRED_DOCS)
    missing = [d for d in CUSTOMER_DOCS if status[d] in ("missing", "rejected")]
    theme.section("Mes papiers")
    if missing:
        summary = f"Il vous manque {len(missing)} papier{'s' if len(missing) > 1 else ''}."
    elif all(status[d] == "ok" for d in CUSTOMER_DOCS):
        summary = "Tous vos papiers sont reçus et vérifiés. Merci !"
    else:
        summary = "Tous vos papiers sont reçus. Votre conseiller les vérifie."
    rows = []
    for d in CUSTOMER_DOCS:
        hint = REDO if status[d] == "rejected" else CUSTOMER_HELP[d] if status[d] == "missing" else ""
        rows.append(f'<div class="sp-doc"><div><div>{theme.esc(DOC_LABELS[d])}</div>'
                    + (f'<div class="sp-muted">{theme.esc(hint)}</div>' if hint else "")
                    + f'</div>{theme.chip(*PAPER_CHIPS[status[d]])}</div>')
    theme.show(f'<div style="margin-bottom:.5rem"><b>{summary}</b></div><div class="sp-docs">{"".join(rows)}</div>')
    if notice := st.session_state.pop("notice_docs", None):
        st.success(notice)
    if notice := st.session_state.pop("notice_docs_refused", None):
        st.error(notice)
    with st.form("upload", clear_on_submit=True):
        doc_type = st.selectbox("Quel papier ?", missing or CUSTOMER_DOCS, format_func=DOC_LABELS.get)
        upload = st.file_uploader("Photo ou PDF", type=FILE_TYPES)
        if st.form_submit_button("Envoyer", type="primary", use_container_width=True):
            if upload is None:
                st.error("Choisissez une photo ou un PDF.")
            elif path := receive_file(doc_type, upload):
                check = DocumentCheck(doc_type, "warning", "à vérifier")
                if settings.ai_document_check and repo.use_quota(
                        conn, "document_check", DAILY_LIMITS["document_check"], c.company_id):
                    with st.spinner("Vérification..."):
                        try:
                            check = check_document(upload.getvalue(), doc_type, c.name)
                        except (LLMError, UnreadableImageError):
                            pass                     # your advisor checks it by hand
                repo.save_document(conn, c.id, check, str(path), sent_by="customer")
                if check.status == "rejected":
                    state.put("notice_docs_refused", f"{DOC_LABELS[doc_type]} à refaire : "
                              f"{customer_reason(check)}. Merci d'en envoyer un autre.")
                else:
                    state.put("notice_docs", "Papier reçu. Merci ! Votre conseiller le vérifie.")
                st.rerun()

# ---------- my study: the devis published by the installer; accept it while it waits ----------
if offer:
    theme.section("Mon étude")
    with st.container(border=True, key="card_devis"):
        system = f"{offer['panels']} panneaux · {offer['kwp']:.2f} kWc".replace(".", ",")
        theme.show(f'<div class="sp-muted">Installation conseillée</div><div style="margin-bottom:.6rem">'
                   f'<b>{system}</b></div>')
        kwh = json.loads(offer["usage_json"] or "[]")
        saving = offer["savings"] or 0
        tiles = []
        if kwh:
            before = monthly_bill(kwh)
            tiles += [("Facture avant", f"{before:.0f} DT", "par mois, en moyenne", "flat"),
                      ("Facture après", f"{max(before - saving, 0):.0f} DT", "par mois, environ", "flat")]
        tiles.append(("Économie", f"{saving:.0f} DT", f"par mois · {format_dt_round(saving * 12)} par an", "flat"))
        if offer["price"]:
            subsidy = offer["subsidy"] or 0
            tiles.append(("Prix", format_dt_round(offer["price"]),
                          f"subvention PROSOL {format_dt_round(subsidy)} · reste "
                          f"{format_dt_round(max(offer['price'] - subsidy, 0))}", "flat"))
        theme.show(theme.kpis(tiles))
        if offer["pdf_path"] and Path(offer["pdf_path"]).exists():
            st.download_button("Télécharger mon devis", Path(offer["pdf_path"]).read_bytes(),
                               file_name="devis_solaire.pdf", mime="application/pdf", use_container_width=True)
        if c.status == "offer_sent":
            with st.popover("J'accepte ce devis", use_container_width=True):
                st.write(f"{advisor} vous contacte ensuite pour signer le contrat PROSOL et préparer vos papiers.")
                if st.button("Confirmer : j'accepte ce devis", type="primary", key="accept_devis",
                             use_container_width=True):
                    repo.update_status(conn, c.id, "signed")
                    repo.add_activity(conn, c.id, "info", "Devis accepté par le client dans son espace")
                    repo.set_next_action(conn, c.id, "Devis accepté : préparer le contrat", date.today())
                    state.put("notice_space", f"Merci ! {advisor} vous contacte pour signer le contrat.")
                    st.rerun()

# ---------- after installation: savings, then recommend a neighbour ----------
if c.status in ("installed", "paid"):
    theme.section("Vos économies")
    if notice := st.session_state.pop("notice_bill", None):
        st.success(notice)
    before = json.loads(offer["bill_json"]).get("amount_to_pay_dt", {}).get("value") if offer else None
    now = repo.bill_after(conn, c.id)
    if now is not None:
        tiles = [("Maintenant", f"{now:.0f} DT", "votre dernière facture", "flat")]
        if before:
            tiles.insert(0, ("Avant", f"{float(before):.0f} DT", "facture du devis", "flat"))
            if float(before) > now:
                tiles[1] = ("Maintenant", f"{now:.0f} DT", f"{float(before) - now:.0f} DT de moins", "flat")
        theme.show(theme.kpis(tiles))
        st.caption("Comparez des factures de la même saison : on consomme plus en été et en hiver.")
    with st.form("bill_after", clear_on_submit=True):
        amount = st.number_input("Montant de votre dernière facture STEG (DT)", min_value=0.0, max_value=100000.0,
                                 value=None, step=1.0, placeholder="Ex. : 18")
        photo = st.file_uploader("Photo de la facture (facultatif)", type=FILE_TYPES)
        if st.form_submit_button("Enregistrer ma facture", use_container_width=True):
            if amount is None:
                st.error("Entrez le montant de la facture.")
            elif photo is None or (path := receive_file("steg_bill", photo)):    # a refused photo saves nothing
                if photo is not None:
                    repo.save_document(conn, c.id, DocumentCheck("steg_bill", "ok", "facture après installation"),
                                       str(path), sent_by="customer")
                repo.save_bill_after(conn, c.id, amount)
                state.put("notice_bill", "Facture enregistrée. Merci !")
                st.rerun()

    theme.section("Signaler un problème")
    if notice := st.session_state.pop("notice_problem", None):
        st.success(notice)
    problems = repo.list_problems(conn, c.id)
    if problems:
        rows = "".join(
            f'<div class="sp-doc"><div><div>{theme.esc(p["kind"])} · {p["created_at"][8:10]}/{p["created_at"][5:7]}</div>'
            f'<div class="sp-muted">{theme.esc(p["text"])}</div></div>'
            f'{theme.chip(*(("Réglé", "ok") if p["solved_at"] else ("Reçu", "info")))}</div>' for p in problems)
        theme.show(f'<div class="sp-docs">{rows}</div>')
    with st.form("problem", clear_on_submit=True):
        kind = st.selectbox("Quel problème ?", PROBLEM_KINDS)
        details = st.text_area("Décrivez le problème", height=80, max_chars=500)
        problem_photo = st.file_uploader("Photo (facultatif)", type=FILE_TYPES)
        if st.form_submit_button("Signaler le problème", use_container_width=True):
            if not details.strip():
                st.error("Décrivez le problème en quelques mots.")
            elif not repo.use_quota(conn, f"space_problem:{c.id}", DAILY_LIMITS["space_problem"], c.company_id):
                st.error(f"Beaucoup de signalements aujourd'hui. Écrivez à {advisor} sur WhatsApp.")
            # a photo of a fault is not a paper: no blur check
            elif problem_photo is None or (path := receive_file("problem", problem_photo, check_blur=False)):
                repo.add_problem(conn, c.id, kind, details.strip(), str(path) if problem_photo is not None else None)
                state.put("notice_problem", f"Problème signalé. {advisor} vous contacte.")
                st.rerun()

    theme.section("Votre avis")
    if notice := st.session_state.pop("notice_review", None):
        st.success(notice)
    review = repo.get_review(conn, c.id)
    if review:
        status = ("Publié sur le site", "ok") if review["status"] == "shown" else ("Envoyé", "info")
        theme.show(f'<div class="sp-docs"><div class="sp-doc"><div><div>{"★" * review["stars"]}</div>'
                   f'<div class="sp-muted">{theme.esc(review["text"])}</div></div>{theme.chip(*status)}</div></div>')
    with st.form("review", clear_on_submit=True):
        st.caption(f"Votre avis aide d'autres familles. Il paraît sur le site de {settings.company_name} après "
                   "validation, signé de votre prénom, de l'initiale de votre nom et de votre ville.")
        stars = st.radio("Votre note", [5, 4, 3, 2, 1], format_func=lambda n: "★" * n + "☆" * (5 - n),
                         horizontal=True)
        opinion = st.text_area("En quelques mots (facultatif)", height=80, max_chars=300)
        if st.form_submit_button("Envoyer mon avis" if not review else "Modifier mon avis", use_container_width=True):
            if not repo.use_quota(conn, f"space_review:{c.id}", DAILY_LIMITS["space_review"], c.company_id):
                st.error("Vous avez déjà envoyé plusieurs avis aujourd'hui. Réessayez demain.")
            else:
                repo.save_review(conn, c.id, int(stars), opinion.strip())
                state.put("notice_review", "Merci pour votre avis !")
                st.rerun()

    theme.section("Recommandez-nous à un voisin")
    if notice := st.session_state.pop("notice_referral", None):
        st.success(notice)
    with st.form("referral", clear_on_submit=True):
        st.caption(f"Un voisin intéressé par le solaire ? {advisor} l'appelle pour une étude gratuite.")
        n1, n2 = st.columns(2)
        neighbour = n1.text_input("Nom du voisin", max_chars=80)
        phone = n2.text_input("Son téléphone", max_chars=20, placeholder="22 123 456")
        agreed = st.checkbox(f"Mon voisin est d'accord pour être appelé par {settings.company_name}.")
        if st.form_submit_button("Envoyer", use_container_width=True):
            if not neighbour.strip() or sum(ch.isdigit() for ch in phone) < 8:
                st.error("Entrez le nom de votre voisin et son numéro (8 chiffres).")
            elif not agreed:
                st.error("Cochez la case : votre voisin doit être d'accord pour être appelé.")
            elif not repo.use_quota(conn, f"space_referral:{c.id}", DAILY_LIMITS["space_referral"], c.company_id):
                st.error("Beaucoup de recommandations aujourd'hui. Réessayez demain.")
            else:
                lead = repo.create_lead(conn, neighbour.strip(), phone.strip(), {}, None, settings.region,
                                        company_id=c.company_id, source="Recommandation")
                repo.add_activity(conn, lead.id, "info", f"Recommandé par {c.name}")
                repo.add_activity(conn, c.id, "info", f"A recommandé {lead.name}")
                state.put("notice_referral", f"Merci ! {advisor} appellera votre voisin.")
                st.rerun()

# ---------- questions: simple ones answered at once, the others go to the advisor ----------
theme.section("Une question ?")
messages = repo.list_messages(conn, c.id)
if messages:
    names = {"customer": "Vous", "agent": "Assistant"}
    bubbles = "".join(
        f'<div class="sp-msg{" me" if m["sender"] == "customer" else ""}"><div class="sp-msg-meta">'
        f'{theme.esc(names.get(m["sender"], advisor))} · {m["created_at"][8:10]}/{m["created_at"][5:7]}</div>'
        f'{theme.esc(m["body"])}</div>' for m in messages)
    theme.show(f'<div class="sp-msgs">{bubbles}</div>')
if notice := st.session_state.pop("notice_question", None):
    st.success(notice)
with st.form("question", clear_on_submit=True):
    question = st.text_area("Votre question (français ou darija)", height=80, max_chars=1000)
    if st.form_submit_button("Envoyer ma question", use_container_width=True):
        if not question.strip():
            st.error("Écrivez votre question.")
        elif not repo.use_quota(conn, f"space_question:{c.id}", DAILY_LIMITS["space_question"], c.company_id):
            st.error(f"Beaucoup de questions aujourd'hui. {advisor} vous répondra dès que possible.")
        else:
            doc_status = repo.document_status(conn, c.id, CUSTOMER_DOCS)
            missing_now = [DOC_LABELS[d] for d in CUSTOMER_DOCS if doc_status[d] in ("missing", "rejected")] \
                if c.status in stages.DOCUMENT_STAGES else []
            reply = agent.answer(question.strip(), settings, c, missing_now)
            repo.add_message(conn, c.id, "customer", question.strip(), needs_installer=reply.needs_installer)
            if reply.needs_installer:        # no automatic answer: the advisor answers
                state.put("notice_question", f"Question envoyée. {advisor} vous répond bientôt.")
            else:
                repo.add_message(conn, c.id, "agent", reply.text)
            st.rerun()
whatsapp_button()
footer()
