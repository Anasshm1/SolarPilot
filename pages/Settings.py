"""Réglages. The responsable: 4 tabs (my company, my website, my team, my account).
A salesperson: only their own account ("Mon compte"). Defaults make the app work from day one."""
import time
from dataclasses import asdict

import streamlit as st

from solarpilot import reference
from solarpilot.config import DEFAULT_COMPANY_ID, DOCUMENT_RETENTION_DAYS, UPLOADS_DIR
from solarpilot.db import repositories as repo
from solarpilot.files import MAX_BYTES, is_image, purge_old_data
from solarpilot.models import Settings
from solarpilot.network import site_url
from solarpilot.ui import state
from solarpilot.ui.components import nav, page_setup

MAX_SITE_PHOTOS = 6

page_setup("Réglages · SolarPilot")
conn = state.db()
s = repo.get_settings(conn)
me = state.require_login(conn, s)
nav(me, s, "pages/Settings.py")

st.title("Réglages" if me.is_owner else "Mon compte")
if notice := st.session_state.pop("notice_settings", None):
    st.success(notice)


def saved(message: str) -> None:
    state.put("notice_settings", message)
    st.rerun()


def save(**changes) -> None:
    repo.save_settings(conn, Settings(**(asdict(s) | changes)))
    saved("C'est enregistré.")


def suffix(upload) -> str:
    return ".png" if upload.name.lower().endswith(".png") else ".jpg"


def my_account() -> None:
    st.caption(f"{me.name} · {repo.ROLES[me.role]}")
    with st.form("my_password", clear_on_submit=True):
        current = st.text_input("Mot de passe actuel", type="password")
        new_password = st.text_input("Nouveau mot de passe (6 caractères minimum)", type="password")
        if st.form_submit_button("Changer mon mot de passe"):
            if repo.login(conn, me.id, current) is None:
                time.sleep(1)
                st.error("Mot de passe actuel incorrect.")
            else:
                try:
                    repo.set_member_password(conn, me.id, new_password)
                except ValueError as exc:
                    st.error(str(exc))
                else:
                    state.refresh_session(conn)        # this session stays open, the others close
                    saved("Mot de passe changé.")
    if st.button("Se déconnecter"):
        state.logout()


if not me.is_owner:
    my_account()
    st.stop()

tab_company, tab_site, tab_team, tab_account = st.tabs(["Entreprise", "Site", "Équipe", "Compte"])

# ---------- my company ----------
with tab_company:
    regions = list(reference.solar()["regions"])
    with st.form("company"):
        name = st.text_input("Nom de l'entreprise", s.company_name)
        phone = st.text_input("Téléphone (WhatsApp)", s.phone)
        logo = st.file_uploader("Logo (PNG ou JPG)", type=["png", "jpg", "jpeg"])
        advisor = st.text_input("Nom du conseiller montré aux clients", s.advisor_name,
                                placeholder="Ex. : Sami, votre conseiller")
        st.subheader("Prix et matériel")
        c1, c2 = st.columns(2)
        price = c1.number_input("Prix installé par kWc (DT)", min_value=500.0, value=float(s.price_per_kwp_dt),
                                step=50.0)
        margin = c2.number_input("Marge (%)", min_value=0.0, max_value=100.0, value=s.margin * 100, step=1.0)
        c3, c4 = st.columns(2)
        panel = c3.number_input("Puissance d'un panneau (W)", min_value=100, max_value=800, value=s.panel_watt,
                                step=5)
        region = c4.selectbox("Gouvernorat", regions, index=regions.index(s.region) if s.region in regions else 0)
        st.subheader("Aide automatique (IA)")
        doc_check = st.toggle("Vérifier avec l'IA les papiers envoyés par les clients", s.ai_document_check)
        st.caption("Les papiers (CIN, contrat...) sont alors envoyés à Google Gemini. Avec l'offre gratuite, "
                   "Google peut utiliser ces données : activez-la seulement avec des documents d'exemple, ou "
                   "avec l'offre payante. Vous gardez toujours le dernier mot.")
        company_submitted = st.form_submit_button("Enregistrer", type="primary", use_container_width=True)
    if company_submitted:
        if logo is not None and (logo.size > MAX_BYTES or not is_image(logo.getvalue())):
            st.error(f"Image illisible ou trop lourde ({MAX_BYTES // (1024 * 1024)} Mo maximum) : {logo.name}. "
                     "Rien n'a été enregistré.")
        else:
            logo_path = s.logo_path
            if logo is not None:
                path = UPLOADS_DIR / f"logo_{DEFAULT_COMPANY_ID}{suffix(logo)}"
                path.write_bytes(logo.getvalue())
                logo_path = str(path)
            save(company_name=name.strip() or s.company_name, phone=phone.strip(), logo_path=logo_path,
                 advisor_name=advisor.strip(), region=region, panel_watt=int(panel), price_per_kwp_dt=price,
                 margin=margin / 100, ai_document_check=doc_check)
    if s.logo_path:
        st.image(s.logo_path, width=120)
    st.caption(f"Production solaire utilisée : {reference.yield_for_region(s.region):.0f} kWh par kWc et par an "
               f"({s.region}).")

    st.subheader("Supprimer les vieux documents")
    st.caption(f"Chaque jour, les documents des dossiers terminés (payés ou perdus) depuis plus de "
               f"{DOCUMENT_RETENTION_DAYS} jours et les anciennes lectures de l'IA sont supprimés. "
               f"Moins de données gardées, moins de risques.")
    if st.button("Supprimer maintenant"):
        st.success(f"{purge_old_data(conn, DOCUMENT_RETENTION_DAYS)} fichier(s) supprimé(s).")

# ---------- my website ----------
with tab_site:
    url = site_url()
    st.caption(f"Votre site : [{url}]({url}) · Le logo se change dans « Entreprise ». Les chiffres (installations, "
               "économie moyenne) et les avis publiés viennent du CRM.")
    with st.form("site"):
        k1, k2, k3 = st.columns(3)
        main_color = k1.color_picker("Couleur principale (boutons)", s.site_color)
        second_color = k2.color_picker("Couleur du bandeau", s.site_color2)
        years = k3.number_input("Années d'expérience (0 : caché)", min_value=0, max_value=80, value=int(s.site_years))
        tagline = st.text_input("Phrase d'accueil", s.site_tagline)
        about = st.text_area("Qui sommes-nous", s.site_about, height=90)
        steps = st.text_area("Comment nous travaillons (une étape par ligne : « Titre : explication »)",
                             s.site_steps, height=130)
        services = st.text_area("Nos services (un par ligne : « Titre : explication »)", s.site_services, height=130)
        zone = st.text_input("Zone d'intervention (séparée par des virgules)", s.site_zone,
                             placeholder="Ex. : Sousse, Monastir, Mahdia")
        photos = st.file_uploader(f"Photos de vos installations ({MAX_SITE_PHOTOS} maximum, remplacent "
                                  "les anciennes)", type=["png", "jpg", "jpeg", "webp"],
                                  accept_multiple_files=True)
        site_submitted = st.form_submit_button("Enregistrer", type="primary", use_container_width=True)
    if site_submitted:
        bad = [f.name for f in photos if f.size > MAX_BYTES or not is_image(f.getvalue())]   # shown to every visitor
        if bad:
            st.error(f"Image illisible ou trop lourde ({MAX_BYTES // (1024 * 1024)} Mo maximum) : "
                     f"{', '.join(bad)}. Rien n'a été enregistré.")
        else:
            photo_paths = s.site_photos
            if photos:
                folder = UPLOADS_DIR / "site" / str(DEFAULT_COMPANY_ID)
                folder.mkdir(parents=True, exist_ok=True)
                for old in folder.glob("*"):
                    old.unlink()
                photo_paths = []
                for i, photo in enumerate(photos[:MAX_SITE_PHOTOS], start=1):
                    path = folder / f"photo_{i}_{int(time.time())}{suffix(photo)}"
                    path.write_bytes(photo.getvalue())
                    photo_paths.append(str(path))
            save(site_tagline=tagline.strip(), site_about=about.strip(), site_zone=zone.strip(),
                 site_photos=photo_paths, site_color=main_color, site_color2=second_color, site_years=int(years),
                 site_steps=steps.strip(), site_services=services.strip())

# ---------- my team ----------
with tab_team:
    st.caption("Chaque personne entre avec son nom et son mot de passe. Le responsable a accès à tout ; "
               "un commercial travaille sur les clients et les devis, sans accès aux réglages.")
    for m in repo.list_members(conn):
        with st.container(border=True, key=f"card_member_{m.id}"):
            t1, t2, t3 = st.columns([3, 2, 2], vertical_alignment="center")
            t1.markdown(f"**{m.name}** · {repo.ROLES[m.role]}"
                        + (" (vous)" if m.id == me.id else "") + ("" if m.active else " · :gray[désactivé]"))
            if m.id == me.id:
                continue                       # own password: in "Mon compte"
            with t2.popover("Mot de passe", use_container_width=True):
                with st.form(f"reset_{m.id}", clear_on_submit=True):
                    new_password = st.text_input("Nouveau mot de passe", type="password")
                    if st.form_submit_button("Enregistrer"):
                        try:
                            repo.set_member_password(conn, m.id, new_password)
                        except ValueError as exc:
                            st.error(str(exc))
                        else:
                            saved(f"Nouveau mot de passe pour {m.name}. Donnez-le-lui en personne.")
            if t3.button("Désactiver" if m.active else "Réactiver", key=f"active_{m.id}",
                         use_container_width=True):
                try:
                    repo.set_member_active(conn, m.id, not m.active)
                except ValueError as exc:
                    st.error(str(exc))
                else:
                    saved(f"{m.name} ne peut plus se connecter." if m.active else f"{m.name} peut se reconnecter.")
    with st.form("add_member", clear_on_submit=True):
        st.markdown("**Ajouter une personne**")
        a1, a2 = st.columns(2)
        new_name = a1.text_input("Nom", placeholder="Ex. : Sami")
        role = a2.selectbox("Rôle", list(repo.ROLES), index=1, format_func=repo.ROLES.get)
        first_password = st.text_input("Mot de passe provisoire (6 caractères minimum)", type="password",
                                       help="La personne pourra le changer dans « Compte ».")
        if st.form_submit_button("Ajouter"):
            try:
                added = repo.add_member(conn, new_name, role, first_password)
            except ValueError as exc:
                st.error(str(exc))
            else:
                saved(f"{added.name} peut maintenant se connecter.")

# ---------- my account ----------
with tab_account:
    my_account()
