"""Customer page: who, the step and the next move first; then documents, messages, history, details."""
from datetime import date
from pathlib import Path

import streamlit as st

from solarpilot.ai.paperwork import AI_PREFIX
from solarpilot.config import LEAD_SOURCES
from solarpilot.core import stages
from solarpilot.core.documents import ALL_DOCS, DOC_LABELS, EXTRA_DOCS, REQUIRED_DOCS, ROOF_360, ROOF_SIDES
from solarpilot.db import repositories as repo
from solarpilot.files import file_zip, save_upload, zip_name
from solarpilot.formatting import days_since, first_name, format_dt_round
from solarpilot.models import DocumentCheck
from solarpilot.network import reachable_from_phone
from solarpilot.output.whatsapp import (followup_message, space_code, space_link, space_message, stage_message,
                                        tel_link, wa_link)
from solarpilot.ui import state, theme
from solarpilot.ui.components import SENDER_LABELS, done_menu, nav, page_setup, pano, temperature_chip

DOC_CHIPS = {"ok": ("Validé", "ok"), "warning": ("À vérifier", "info"), "rejected": ("Refusé", "bad"),
             "missing": ("Manquant", "neutral")}

page_setup("Client · SolarPilot")
conn = state.db()
settings = repo.get_settings(conn)
member = state.require_login(conn, settings)
nav(member, settings, "pages/Customer_list.py")   # a client file belongs to "Clients"

customer_id = state.get("customer_id") or st.query_params.get("id")
try:
    c = repo.get_customer(conn, int(customer_id))
except (TypeError, ValueError, KeyError):
    st.switch_page("app.py")
published = repo.latest_offer(conn, c.id, published_only=True) is not None


def whatsapp_text() -> str:
    """The message that fits the step: step news, a reminder about the devis, or the space link."""
    if c.status in ("paid", "lost"):
        return f"Bonjour {first_name(c.name)}, "
    return stage_message(c) or (followup_message(c, settings, published) if c.status == "offer_sent"
                                else space_message(c, settings))


# ---------- who ----------
st.title(theme.plain(c.name))
facts = " · ".join([c.phone or "pas de téléphone"] + ([f"Source : {c.source.lower()}"] if c.source else [])
                   + [f"Commercial : {c.salesperson or 'non attribué'}"])
theme.show(f'<div class="sp-row-title" style="font-weight:400">{theme.esc(facts)} {temperature_chip(c)}</div>')
if c.status == "contact" and c.temperature_reason:
    st.caption(f"Projet : {c.temperature_reason}")
left, right = st.columns([5, 6], gap="large")   # PC: the file on the left, its papers and talk on the right
with left:
    link = space_link(c)
    if c.phone:
        with st.container(key="pair_contact"):
            k1, k2 = st.columns(2)
            k1.link_button("Appeler", tel_link(c.phone), use_container_width=True)
            k2.link_button("WhatsApp", wa_link(c.phone, whatsapp_text()), use_container_width=True)
        if not reachable_from_phone(link):
            st.caption(":red[Ce PC n'est connecté à aucun réseau : le lien de l'espace client ne s'ouvrira pas sur "
                       "le téléphone du client. Connectez le PC au Wi-Fi (ou au partage de connexion du téléphone).]")

    # ---------- the step and the next move ----------
    stage = stages.get(c.status)
    position, total = stages.progress(c.status)
    nxt = stages.next_stage(c.status)
    with st.container(border=True, key="card_stage"):
        if c.status == "lost":
            reason = f" ({theme.esc(c.lost_reason)})" if c.lost_reason else ""
            theme.show(f'<div class="sp-head">{theme.chip("Perdu", "bad")}<span class="sp-muted">depuis '
                       f'{days_since(c.stage_since)} j{reason}</span></div>')
        else:
            theme.show(f'<div class="sp-head"><b>{theme.esc(stage.label)}</b><span class="sp-muted">depuis '
                       f'{days_since(c.stage_since)} j</span><span class="sp-muted sp-right">Étape {position} sur '
                       f'{total}</span></div>{theme.steps(position, total, [s.label for s in stages.STAGES])}')
        if c.status == "contact":
            if st.button("Faire un devis", type="primary", use_container_width=True):
                state.start_offer(c.id)
        elif nxt:
            if st.button(f"Passer à « {nxt.label} »", type="primary", use_container_width=True):
                repo.update_status(conn, c.id, nxt.key)
                state.put("notice_stage", (c.id, nxt.label))
                st.rerun()
        elif c.status == "lost":
            if st.button("Reprendre ce client", type="primary", use_container_width=True):
                repo.update_status(conn, c.id, "contact")
                st.rerun()
        if c.status in ("contact", "offer_sent"):          # closes the task in "Aujourd'hui"
            done_menu(conn, c, "call" if c.status == "contact" else "followup",
                      "Appel fait" if c.status == "contact" else "Relance faite", f"done_{c.id}")
        if c.status not in ("lost", "paid"):
            with st.container(key="lost_box"):
                with st.popover("Marquer comme perdu"):
                    lost_reason = st.selectbox("Raison", stages.LOST_REASONS, key="lost_reason")
                    if st.button("Confirmer", key="lost_ok"):
                        repo.update_status(conn, c.id, "lost", lost_reason)
                        st.rerun()

    if (notice := state.get("notice_stage")) and notice[0] == c.id:
        st.session_state.pop("notice_stage")
        st.success(f"Étape passée à « {notice[1]} ».")
        if c.phone:
            st.link_button(f"Prévenir {first_name(c.name)} sur WhatsApp", wa_link(c.phone, whatsapp_text()),
                           type="primary", use_container_width=True)

    # ---------- devis ----------
    offer = repo.latest_offer(conn, c.id)
    if offer:
        system = f"{offer['panels']} panneaux · {offer['kwp']:.2f} kWc".replace(".", ",")
        shown = theme.chip("Publié dans l'espace", "ok") if offer["published"] else theme.chip("Pas encore publié")
        theme.show(f'<div><span class="sp-muted">Devis</span> <b>{system}</b> · {format_dt_round(offer["price"] or 0)}'
                   f' · économie <b>{offer["savings"]:.0f} DT/mois</b> {shown}</div>')
        if not offer["published"] and st.button("Publier dans l'espace client", type="primary",
                                                 key=f"publish_{offer['id']}", use_container_width=True):
            repo.publish_offer(conn, offer["id"])
            state.put("notice_published", c.id)
            st.rerun()
        if state.get("notice_published") == c.id:
            st.session_state.pop("notice_published")
            st.success("Étude publiée : le client la voit dans son espace.")
            if c.phone:
                st.link_button(f"Prévenir {first_name(c.name)} sur WhatsApp", wa_link(
                    c.phone, f"Bonjour {first_name(c.name)}, votre étude solaire est prête dans votre espace : "
                             f"{space_link(c)} — {settings.company_name}"), use_container_width=True)
        with st.container(key="pair_offer"):
            d1, d2 = st.columns(2)
            pdf = Path(offer["pdf_path"]) if offer["pdf_path"] else None
            if pdf and pdf.exists():
                d1.download_button("Télécharger", pdf.read_bytes(), file_name=pdf.name,
                                   mime="application/pdf", use_container_width=True)
            if d2.button("Nouveau devis", use_container_width=True):
                state.start_offer(c.id)
    elif c.status != "contact":
        st.caption("Pas encore de devis.")
        if st.button("Faire un devis"):
            state.start_offer(c.id)

    # ---------- reminder ----------
    if c.next_action:
        with st.container(border=True, key="card_next"):
            n1, n2 = st.columns([2, 1], vertical_alignment="center")
            when = f" · {c.next_action_date:%d/%m/%Y}" if c.next_action_date else ""
            late = (" " + theme.chip("En retard", "bad")) if c.next_action_date and c.next_action_date < date.today() \
                else ""
            n1.markdown(f'<div class="sp-muted">Prochaine action</div><div><b>{theme.esc(c.next_action)}</b>'
                        f'{when}{late}</div>', unsafe_allow_html=True)
            with n2:
                done_menu(conn, c, "reminder", "C'est fait", f"done_next_{c.id}")
    for p in [p for p in repo.list_problems(conn, c.id) if not p["solved_at"]]:
        with st.container(border=True, key=f"card_problem_{p['id']}"):
            st.markdown(f"**Problème signalé : {theme.plain(p['kind'])}** · {p['created_at'][8:10]}/{p['created_at'][5:7]}")
            st.markdown(theme.plain(p["text"]))
            if p["photo_path"] and Path(p["photo_path"]).exists():
                if p["photo_path"].endswith(".pdf"):
                    st.download_button("Ouvrir la photo", Path(p["photo_path"]).read_bytes(),
                                       file_name=Path(p["photo_path"]).name, key=f"problem_pdf_{p['id']}")
                else:
                    st.image(p["photo_path"], width=320)
            if st.button("Problème réglé", key=f"solve_{p['id']}", type="primary"):
                repo.solve_problem(conn, p["id"])
                st.rerun()
    if (review := repo.get_review(conn, c.id)) is not None:
        with st.container(border=True, key=f"card_review_{review['id']}"):
            st.markdown(f"**Avis du client : {'★' * review['stars']}{'☆' * (5 - review['stars'])}** · "
                        f"{repo.REVIEW_STATUS[review['status']]}")
            if review["text"]:
                st.markdown(theme.plain(review["text"]))
            st.caption(f"Signé sur le site : {repo.public_name(c.name, c.address)}")
            r1, r2 = st.columns(2)
            if review["status"] != "shown" and r1.button("Publier sur le site", key=f"review_show_{review['id']}",
                                                         type="primary", use_container_width=True):
                repo.set_review_status(conn, review["id"], "shown")
                st.rerun()
            if review["status"] != "hidden" and r2.button("Ne pas publier" if review["status"] == "new"
                                                          else "Retirer du site", key=f"review_hide_{review['id']}",
                                                          use_container_width=True):
                repo.set_review_status(conn, review["id"], "hidden")
                st.rerun()
    with st.expander("Ajouter un rappel"):
        with st.form("next_action", clear_on_submit=True):
            text = st.text_input("Prochaine action", placeholder="Ex. : appeler pour fixer la visite")
            when = st.date_input("Date", date.today(), format="DD/MM/YYYY")
            if st.form_submit_button("Ajouter le rappel"):
                if text.strip():
                    repo.set_next_action(conn, c.id, text.strip(), when)
                    st.rerun()

with right:
    status = repo.document_status(conn, c.id, ALL_DOCS)
    valid = sum(1 for d in REQUIRED_DOCS if status[d] == "ok")
    messages = repo.list_messages(conn, c.id)
    waiting = sum(1 for m in messages if m["needs_installer"])
    tab_docs, tab_messages, tab_history, tab_info = st.tabs(
        [f"Documents {valid}/{len(REQUIRED_DOCS)}", f"Messages ({waiting})" if waiting else "Messages",
         "Historique", "Infos"])

    # ---------- documents ----------
    with tab_docs:
        st.markdown(f"**Dossier PROSOL : {valid}/{len(REQUIRED_DOCS)} documents validés**")
        rows = "".join(f'<div class="sp-doc"><span>{theme.esc(DOC_LABELS[d])}</span>'
                       f'{theme.chip(*DOC_CHIPS[status[d]])}</div>' for d in REQUIRED_DOCS)
        theme.show(f'<div class="sp-docs">{rows}</div>')
        extras = [f"{DOC_LABELS[d]} : {DOC_CHIPS[status[d]][0].lower()}" for d in EXTRA_DOCS if status[d] != "missing"]
        st.caption("Liste officielle de la STEG (PROSOL Elec Économique, octobre 2025)."
                   + (f" Autres pièces : {', '.join(extras)}." if extras else ""))
        if valid == len(REQUIRED_DOCS) and c.status == "signed":
            st.success("Tous les documents sont validés : passez à « Dossier complet ».")
        # The whole file in one ZIP (validated documents, devis, summary), built only on demand.
        if valid == 0:
            st.caption("Le dossier pour la STEG se prépare dès qu'un document est validé.")
        elif st.button("Préparer le dossier pour la STEG",
                       type="primary" if valid == len(REQUIRED_DOCS) else "secondary"):
            state.put("zip", (c.id, file_zip(conn, c, settings)))
            repo.add_activity(conn, c.id, "document", "Dossier exporté en ZIP")
        ready = state.get("zip")
        if ready and ready[0] == c.id:
            st.download_button("Télécharger le dossier", ready[1], file_name=zip_name(c), mime="application/zip",
                               type="primary")

        docs = repo.list_documents(conn, c.id)
        roof = {d["type"]: d["file_path"] for d in docs                     # latest photo of each kind
                if d["type"] in (ROOF_360, *ROOF_SIDES) and d["file_path"] and Path(d["file_path"]).exists()}
        if roof:
            st.markdown("**Toit du client**")
            if ROOF_360 in roof:
                pano(roof[ROOF_360], height=280)
            sides = [s for s in ROOF_SIDES if s in roof]
            for start in range(0, len(sides), 2):
                for col, side in zip(st.columns(2), sides[start:start + 2]):
                    col.image(roof[side], caption=DOC_LABELS[side].replace("Toit : ", "").capitalize(),
                              use_container_width=True)

        # Documents sent by the customer: look, then validate or refuse. A refusal by the AI check
        # can be overruled.
        latest = {d["type"]: d["id"] for d in docs}               # a newer copy replaces a refused one
        for d in docs:
            by_ai = d["check_status"] == "rejected" and (d["check_notes"] or "").startswith(AI_PREFIX) \
                and latest[d["type"]] == d["id"]
            if (d["check_status"] != "warning" and not by_ai) or not d["file_path"] \
                    or not Path(d["file_path"]).exists():
                continue
            with st.container(border=True):
                who = "le client" if d["sent_by"] == "customer" else "vous"
                title = "Refusé automatiquement (IA)" if by_ai else "À vérifier"
                st.markdown(f"**{title} : {DOC_LABELS.get(d['type'], d['type'])}** · envoyé par {who}")
                if (d["check_notes"] or "").startswith(AI_PREFIX):
                    st.caption(theme.plain(d["check_notes"]))
                path = Path(d["file_path"])
                if path.suffix == ".pdf":
                    st.download_button("Ouvrir le document", path.read_bytes(), file_name=path.name,
                                       mime="application/pdf", key=f"pdf_{d['id']}")
                else:
                    st.image(str(path), width=320)
                with st.container(key=f"pair_review_{d['id']}"):
                    v1, v2 = st.columns(2)
                    if v1.button("Accepter quand même" if by_ai else "Accepter", key=f"ok_{d['id']}",
                                 type="secondary" if by_ai else "primary", use_container_width=True):
                        repo.review_document(conn, d["id"], True)
                        st.rerun()
                    if v2.button("Refuser", key=f"ko_{d['id']}", use_container_width=True):
                        repo.review_document(conn, d["id"], False)
                        st.rerun()
        with st.form("upload", clear_on_submit=True):
            doc_type = st.selectbox("Ajouter un document", ALL_DOCS, format_func=DOC_LABELS.get)
            upload = st.file_uploader("Fichier", type=["jpg", "jpeg", "png", "webp", "pdf"])
            if st.form_submit_button("Ajouter au dossier"):
                if upload is None:
                    st.error("Choisissez un fichier.")
                else:
                    try:
                        path = save_upload(c.company_id, c.id, doc_type, upload.name, upload.getvalue())
                    except ValueError as exc:
                        st.error(str(exc))
                    else:
                        repo.save_document(conn, c.id, DocumentCheck(doc_type, "ok", "ajouté par l'installateur"),
                                           str(path))
                        st.rerun()

    # ---------- messages ----------
    with tab_messages:
        if not messages:
            st.caption("Aucun message. Le client peut écrire depuis son espace.")
        else:
            bubbles = []
            for m in messages:
                mine = m["sender"] == "installer"
                badge = (" " + theme.chip("À répondre", "action")) if m["needs_installer"] else ""
                bubbles.append(f'<div class="sp-msg{" me" if mine else ""}"><div class="sp-msg-meta">'
                               f'{SENDER_LABELS[m["sender"]]} · {m["created_at"][8:10]}/{m["created_at"][5:7]} '
                               f'{m["created_at"][11:16]}{badge}</div>{theme.esc(m["body"])}</div>')
            theme.show(f'<div class="sp-msgs">{"".join(bubbles)}</div>')
        with st.form("reply", clear_on_submit=True):
            reply = st.text_area("Votre réponse", height=80)
            if st.form_submit_button("Répondre", type="primary"):
                if reply.strip():
                    repo.add_message(conn, c.id, "installer", reply.strip())
                    state.put(f"last_reply_{c.id}", reply.strip())
                    st.rerun()
        if state.get(f"last_reply_{c.id}") and c.phone:
            st.link_button("Envoyer aussi la réponse sur WhatsApp", wa_link(c.phone, state.get(f"last_reply_{c.id}")))

    # ---------- history ----------
    with tab_history:
        with st.form("note", clear_on_submit=True):
            note = st.text_input("Ajouter une note", placeholder="Ex. : visite faite, toit en terrasse")
            if st.form_submit_button("Ajouter") and note.strip():
                repo.add_note(conn, c.id, note.strip())
                st.rerun()
        for row in repo.timeline(conn, c.id):
            who = f" · {theme.plain(row['actor'])}" if row["actor"] else ""
            st.markdown(f":gray[{row['created_at'][8:10]}/{row['created_at'][5:7]} {row['created_at'][11:16]}] "
                        f"{theme.plain(row['text'])}{who}")

    # ---------- details ----------
    with tab_info:
        with st.form("info"):
            name = st.text_input("Nom", c.name)
            phone = st.text_input("Téléphone", c.phone)
            address = st.text_input("Adresse", c.address)
            steg_ref = st.text_input("Référence STEG", c.steg_ref)
            i1, i2 = st.columns(2)
            names = repo.team_names(conn)
            team = [""] + names + ([c.salesperson] if c.salesperson and c.salesperson not in names else [])
            salesperson = i1.selectbox("Commercial", team, index=team.index(c.salesperson),
                                       format_func=lambda s: s or "Non attribué")
            sources = [""] + LEAD_SOURCES
            source = i2.selectbox("Source", sources, index=sources.index(c.source) if c.source in sources else 0,
                                  format_func=lambda s: s or "—")
            if st.form_submit_button("Enregistrer"):
                c.name, c.phone, c.address, c.steg_ref = name.strip() or c.name, phone.strip(), address.strip(), steg_ref.strip()
                c.salesperson, c.source = salesperson, source
                repo.save_customer(conn, c)
                repo.add_activity(conn, c.id, "info", "Informations modifiées")
                st.rerun()
        st.markdown("**Espace client**")
        st.caption(f"Lien privé, à ne partager qu'avec ce client : [ouvrir l'espace client]({link})"
                   + (f" · code d'accès : {space_code(c)}" if space_code(c) else ""))
        if not space_code(c):
            st.caption("Ajoutez un téléphone pour protéger l'espace client par un code.")
        if c.phone:
            st.link_button("Envoyer le lien sur WhatsApp", wa_link(c.phone, space_message(c, settings)))
