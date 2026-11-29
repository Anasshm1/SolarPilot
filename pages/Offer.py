"""Devis from a STEG bill, in 3 steps: Facture -> Devis -> Envoi. For a new customer or an
existing contact (the code keeps the word "offer" for it)."""
import hashlib
from datetime import date, timedelta
from pathlib import Path

import streamlit as st

from solarpilot import reference
from solarpilot.ai.bill_reader import read_bill
from solarpilot.core.finance import kit_category
from solarpilot.core.offer import build_offers
from solarpilot.db import repositories as repo
from solarpilot.errors import LLMError, SolarPilotError, UnreadableImageError
from solarpilot.formatting import format_dt_round as dt
from solarpilot.models import BillData, Customer
from solarpilot.output.offer_pdf import build_offer_pdf
from solarpilot.output.whatsapp import offer_message, wa_link
from solarpilot.ui import state, theme
from solarpilot.ui.components import nav, page_setup

page_setup("Devis · SolarPilot")
conn = state.db()
settings = repo.get_settings(conn)
member = state.require_login(conn, settings)
nav(member, settings, "pages/Offer.py")

customer_id = state.get("offer_customer_id")
existing: Customer | None = None
if customer_id is not None:
    try:
        existing = repo.get_customer(conn, customer_id)
    except KeyError:
        state.put("offer_customer_id", None)

if st.button("← Retour"):
    if existing:
        state.open_customer(existing.id)
    st.switch_page("app.py")
st.title("Devis" + (f" · {theme.plain(existing.name)}" if existing else ""))

bill: BillData | None = state.get("bill")
saved_id = state.get("saved_customer_id")
editing = bill is None or state.get("edit") or not bill.electricity_kwh.value
theme.show(theme.flow(["Facture", "Devis", "Envoi"], 0 if editing else 2 if saved_id is not None else 1))

# ---------- 1. the bill ----------
if bill is None:
    sent = [d for d in repo.list_documents(conn, existing.id) if d["type"] == "steg_bill" and d["file_path"]
            and Path(d["file_path"]).exists() and Path(d["file_path"]).suffix != ".pdf"] if existing else []
    if sent:
        with st.container(border=True):
            st.markdown("**Facture envoyée par le client**")
            st.image(sent[-1]["file_path"], width=320)
            if st.button("Lire cette facture", type="primary"):
                with st.spinner("Lecture de la facture..."):
                    try:
                        state.put("bill", read_bill(Path(sent[-1]["file_path"]).read_bytes()))
                        st.rerun()
                    except UnreadableImageError:
                        st.error("Cette photo n'est pas lisible. Tapez les chiffres de la facture.")
                    except LLMError:
                        st.error("Lecture impossible pour le moment. Tapez les chiffres de la facture.")
    photo = st.file_uploader("Photo de la facture STEG", type=["jpg", "jpeg", "png", "webp"],
                             key=f"photo_{state.get('offer_no', 0)}")
    if photo is not None:
        digest = hashlib.sha256(photo.getvalue()).hexdigest()
        if state.get("bill_hash") != digest:            # read each photo only once
            state.put("bill_hash", digest)
            with st.spinner("Lecture de la facture..."):
                try:
                    state.put("bill", read_bill(photo.getvalue()))
                    st.rerun()
                except UnreadableImageError:
                    st.error("Ce n'est pas une facture STEG lisible. Reprenez la photo, bien à plat.")
                except LLMError:
                    st.error("Lecture impossible pour le moment. Saisissez la consommation à la main.")
    if st.button("Taper les chiffres"):
        state.put("bill", BillData.empty())
        state.put("edit", True)
        st.rerun()
    st.stop()

kwh = bill.electricity_kwh.value
end = date.fromisoformat(bill.period_end.value) if bill.period_end.value else date.today()
start = date.fromisoformat(bill.period_start.value) if bill.period_start.value else None
months = bill.months.value or (round((end - start).days / 30.4) if start else 2)

if (bill.electricity_kwh.uncertain or bill.amount_to_pay_dt.uncertain) and not state.get("edit"):
    st.warning("Vérifiez la consommation sur la facture.")
if bill.estimated_reading:
    st.info("Facture estimée : la STEG n'a pas lu le compteur cette fois. La vraie consommation peut être "
            "un peu différente. Si possible, utilisez une facture avec un vrai relevé.")
if kwh and not state.get("edit"):
    c1, c2 = st.container(key="line_bill").columns([3, 1], vertical_alignment="center")
    c1.markdown(f"**Facture :** {kwh:,.0f} kWh en {months} mois".replace(",", " ")
                + (f" · {bill.power_kva.value:g} kVA" if bill.power_kva.value else ""))
    if c2.button("Modifier", disabled=saved_id is not None):
        state.put("edit", True)
        st.rerun()

if state.get("edit") or not kwh:
    with st.form("bill_form"):
        st.markdown("**Valeurs de la facture**")
        new_kwh = st.number_input("Consommation (kWh)", min_value=0, value=int(kwh or 0), step=10)
        c1, c2 = st.columns(2)
        new_months = c1.number_input("Nombre de mois", min_value=1, max_value=12, value=int(months))
        new_kva = c2.number_input("Puissance (kVA)", min_value=0, max_value=30,
                                  value=int(bill.power_kva.value or 0))
        new_end = st.date_input("Date de fin de la facture", end, format="DD/MM/YYYY")
        if st.form_submit_button("OK", type="primary", use_container_width=True):
            if new_kwh <= 0:
                st.error("Entrez la consommation en kWh.")
            else:
                bill.electricity_kwh.value, bill.electricity_kwh.uncertain = float(new_kwh), False
                bill.amount_to_pay_dt.uncertain = False
                bill.months.value = int(new_months)
                bill.power_kva.value = float(new_kva) or None
                bill.period_end.value = new_end.isoformat()
                bill.period_start.value = (new_end - timedelta(days=round(new_months * 30.4))).isoformat()
                state.put("bill", bill)
                state.put("edit", False)
                st.rerun()
    if st.button("Annuler"):
        state.reset_offer()
        st.rerun()
    st.stop()

# ---------- 2. the offer ----------
try:
    usage, offers = build_offers(bill, settings)
except SolarPilotError as exc:
    st.error(str(exc))
    st.stop()

names = {1: ["Conseillé"], 2: ["Petit", "Conseillé"], 3: ["Petit", "Moyen", "Conseillé"]}[len(offers)]
choice = st.radio("Taille", names, index=len(names) - 1, horizontal=True,
                  label_visibility="collapsed", disabled=saved_id is not None)
best = offers[names.index(choice)]

with st.container(border=True, key="card_offer"):
    c1, c2 = st.container(key="pair_metrics").columns(2)
    c1.metric("Économie", f"{best.monthly_savings_dt:.0f} DT / mois")
    c2.metric("Rentabilisé en", f"{best.payback_years:.0f} ans")
    st.markdown(f"**{best.option.panels} panneaux** · {best.option.kwp:.2f} kWc".replace(".", ",")
                + f"  \nPrix {dt(best.price_dt)} − subvention {dt(best.subsidy_dt)} = "
                  f"**{dt(best.net_price_dt)}**")
yearly_kwh = sum(usage.kwh)
kit = kit_category(yearly_kwh, reference.prosol())
if kit and best.subsidy_dt == 0:
    st.caption(f"Ce foyer ({yearly_kwh:,.0f} kWh par an) peut avoir le kit PROSOL Elec Économique : "
               f"plus de {kit['kwp_min'] * 1000:.0f} Wc et jusqu'à {kit['kwp_max'] * 1000:.0f} Wc. "
               "Ce système n'a pas cette taille, donc pas de subvention.".replace(",", " "))
elif yearly_kwh < reference.prosol()["programs"][0]["annual_kwh_min"]:
    st.caption("Moins de 1 200 kWh par an : ce foyer relève du PROSOL Elec Social (installation gratuite, "
               "à confirmer). Aucune subvention n'est comptée dans ce devis.")

# ---------- 3. send ----------
if saved_id is None:
    with st.form("send_form"):
        c1, c2 = st.columns(2)
        name = c1.text_input("Nom du client", existing.name if existing else (bill.customer_name.value or ""))
        phone = c2.text_input("Téléphone", existing.phone if existing else "", placeholder="22 123 456")
        if st.form_submit_button("Créer le devis", type="primary", use_container_width=True):
            if not name.strip():
                st.error("Entrez le nom du client.")
            else:
                # the same person twice (same phone, same bill or same name) keeps one file
                customer = existing or repo.find_customer(conn, phone.strip(), bill.steg_ref.value or "",
                                                          name.strip())
                if customer:
                    if not existing:
                        state.put("offer_merged", True)
                    customer.name, customer.phone = name.strip(), phone.strip() or customer.phone
                    customer.address = customer.address or (bill.address.value or "")
                    customer.steg_ref = customer.steg_ref or (bill.steg_ref.value or "")
                    repo.save_customer(conn, customer)
                    if customer.status == "contact":
                        repo.update_status(conn, customer.id, "offer_sent")
                else:
                    customer = Customer(id=None, name=name.strip(), phone=phone.strip(),
                                        address=bill.address.value or "",
                                        steg_ref=bill.steg_ref.value or "", region=settings.region,
                                        status="offer_sent", source="Visite",
                                        salesperson=state.user())
                    repo.save_customer(conn, customer)
                pdf = build_offer_pdf(customer, usage, offers, settings, names.index(choice))
                state.put("saved_offer_id", repo.save_offer(conn, customer.id, bill, usage, best, str(pdf)))
                state.put("saved_customer_id", customer.id)
                state.put("pdf_path", str(pdf))
                st.rerun()
    if st.button("Annuler"):
        state.reset_offer()
        st.rerun()
else:
    customer = repo.get_customer(conn, saved_id)
    pdf_path = Path(state.get("pdf_path"))
    offer_id = state.get("saved_offer_id")
    shown = repo.latest_offer(conn, customer.id, published_only=True)
    published = bool(offer_id and shown and shown["id"] == offer_id)
    st.success(f"Devis enregistré dans la fiche de {theme.plain(customer.name)}.")
    if st.session_state.pop("offer_merged", False):
        st.info("Ce client était déjà dans le CRM : le devis est ajouté à sa fiche, sans doublon.")
    if published:
        st.success("Étude publiée dans l'espace client.")
    elif offer_id:                      # publish first: the WhatsApp message then carries the space link
        if st.button("Publier dans l'espace client", type="primary", use_container_width=True):
            repo.publish_offer(conn, offer_id)
            st.rerun()
        st.caption("Le client verra « Mon étude » dans son espace : installation, factures avant et après, "
                   "économies, prix et subvention. Le message WhatsApp donne le lien une fois l'étude publiée.")
    c1, c2 = st.container(key="pair_send").columns(2)
    if customer.phone:
        c1.link_button("Envoyer sur WhatsApp",
                       wa_link(customer.phone, offer_message(customer, best, settings, published)),
                       type="primary" if published else "secondary", use_container_width=True)
    c2.download_button("Télécharger le devis", pdf_path.read_bytes(), file_name=pdf_path.name,
                       mime="application/pdf", use_container_width=True)
    c3, c4 = st.container(key="pair_next").columns(2)
    if c3.button("Voir le client", use_container_width=True):
        state.open_customer(customer.id)
    if c4.button("Faire un autre devis", use_container_width=True):
        state.reset_offer()
        st.rerun()
