"""Labels and small pieces shared by the screens."""
from datetime import date, timedelta

import streamlit as st

from solarpilot.core import stages
from solarpilot.formatting import days_since, format_dt, format_dt_round  # noqa: F401 (re-exported)
from solarpilot.models import Customer
from solarpilot.ui import state, theme

# One source of truth: the stage labels come from solarpilot/core/stages.py.
STATUS_LABELS = {key: stage.label for key, stage in stages.BY_KEY.items()}

# Heat of a new contact: word and label color.
TEMPERATURES = {"hot": ("Chaud", "hot"), "warm": ("Tiède", "warm"), "cold": ("Froid", "cold")}
TEMPERATURE_ORDER = {"hot": 0, "warm": 1, "": 2, "cold": 3}

SENDER_LABELS = {"customer": "Client", "agent": "Assistant", "installer": "Vous"}


def stage_chip(status: str) -> str:
    return theme.chip(STATUS_LABELS[status], "bad" if status == "lost" else "neutral")


def temperature_chip(c: Customer) -> str:
    """Hot, warm or cold, only while the customer is a new contact."""
    if c.status != "contact" or c.temperature not in TEMPERATURES:
        return ""
    text, kind = TEMPERATURES[c.temperature]
    return theme.chip(text, kind)


def customer_row(c: Customer, detail: str, key: str) -> None:
    """One customer on a card: name, step, heat, one line of detail, "Ouvrir" on the right."""
    with st.container(border=True, key=f"card_{key}_{c.id}"):
        left, right = st.columns([5, 2], vertical_alignment="center")
        left.markdown(f'<div class="sp-row-title">{theme.esc(c.name)} {stage_chip(c.status)} '
                      f'{temperature_chip(c)}</div><div class="sp-muted">{theme.esc(detail)}</div>',
                      unsafe_allow_html=True)
        if right.button("Ouvrir", key=f"{key}_{c.id}", use_container_width=True):
            state.open_customer(c.id)


# The CRM's places: page, label (PC sidebar), short label (phone bar), icon. Actions stay buttons.
PLACES = [("app.py", "Aujourd'hui", "Aujourd'hui", ":material/today:"),
          ("pages/Customer_list.py", "Clients", "Clients", ":material/groups:"),
          ("pages/Dashboard.py", "Tableau de bord", "Tableau", ":material/bar_chart:"),
          ("pages/Settings.py", "Réglages", "Réglages", ":material/settings:")]


def page_setup(title: str) -> None:
    """Every CRM screen: full width on a PC, the sidebar open (it holds the navigation)."""
    st.set_page_config(page_title=title, page_icon="☀️", layout="wide", initial_sidebar_state="expanded")
    theme.apply()


def nav(member, settings, current: str) -> None:
    """Navigation: a sidebar on a PC, a bar at the bottom on a phone (the CSS shows one of the two)."""
    places = [(page, "Mon compte" if page.endswith("Settings.py") and not member.is_owner else label,
               "Compte" if page.endswith("Settings.py") and not member.is_owner else short, icon)
              for page, label, short, icon in PLACES]
    with st.sidebar:
        theme.show(f'<div class="sp-brand">{theme.esc(settings.company_name)}</div>'
                   f'<div class="sp-muted">{theme.esc(member.name)}</div>')
        for page, label, _, icon in places:
            with st.container(key=f"navside_{'on' if page == current else 'off'}_{page.rsplit('/', 1)[-1][:-3]}"):
                st.page_link(page, label=label, icon=icon)
    with st.container(key="navbar"):
        for column, (page, _, short, icon) in zip(st.columns(len(places)), places):
            with column, st.container(key=f"navbtm_{'on' if page == current else 'off'}_{page.rsplit('/', 1)[-1][:-3]}"):
                st.page_link(page, label=short, icon=icon)


def new_contact_actions(conn, settings, member) -> None:
    """"Nouveau devis" and "Nouveau client", and the short form of a new client (no bill needed)."""
    with st.container(key="pair_actions"):
        b1, b2 = st.columns(2)
        if b1.button("Nouveau devis", type="primary", use_container_width=True):
            state.start_offer(None)
        new_contact_button(b2)
    new_contact_form(conn, settings, member)


def new_contact_button(where) -> None:
    if where.button("Nouveau client", use_container_width=True):
        state.put("show_new_contact", not state.get("show_new_contact", False))


def new_contact_form(conn, settings, member) -> None:
    """The short form of a new client (no bill needed), shown after "Nouveau client"."""
    from solarpilot.config import LEAD_SOURCES
    from solarpilot.db import repositories as repo
    if not state.get("show_new_contact"):
        return
    with st.form("new_contact"):
        name = st.text_input("Nom")
        phone = st.text_input("Téléphone", placeholder="22 123 456")
        c1, c2 = st.columns(2)
        source = c1.selectbox("Source", LEAD_SOURCES)
        team = [""] + repo.team_names(conn)
        who = c2.selectbox("Commercial", team, format_func=lambda s: s or "Non attribué",
                           index=team.index(member.name) if member.name in team else 0)
        note = st.text_input("Note", placeholder="Ex. : maison à Hammam Sousse, veut installer cet été")
        if st.form_submit_button("Enregistrer", type="primary", use_container_width=True):
            if not name.strip():
                st.error("Entrez le nom.")
            else:
                c = Customer(id=None, name=name.strip(), phone=phone.strip(), address="", steg_ref="",
                             region=settings.region, status="contact", source=source, salesperson=who)
                repo.save_customer(conn, c)
                if note.strip():
                    repo.add_note(conn, c.id, note.strip())
                state.put("show_new_contact", False)
                state.open_customer(c.id)


NEXT_REMINDERS = [("Demain", 1), ("Dans 3 jours", 3), ("Dans 1 semaine", 7), ("Pas de rappel", 0)]


def done_menu(conn, c: Customer, kind: str, label: str, key: str) -> None:
    """Mark a call, a follow-up or a reminder as done and plan the next reminder in the same tap.
    kind: "call" | "followup" | "reminder"."""
    from solarpilot.db import repositories as repo
    with st.popover(label, use_container_width=True):
        st.caption("C'est fait. Prochain rappel ?")
        for text, days in NEXT_REMINDERS:
            if st.button(text, key=f"{key}_{days}", use_container_width=True):
                if kind == "reminder":
                    repo.complete_next_action(conn, c.id)
                else:
                    repo.touch(conn, c.id, "Client appelé" if kind == "call" else "Client relancé")
                if days:
                    repo.set_next_action(conn, c.id, "Relancer le devis" if kind == "followup" else "Rappeler",
                                         date.today() + timedelta(days=days))
                st.rerun()


def task_row(conn, settings, c: Customer, reason: str) -> None:
    """One task of the day: the name opens the file, the button does the task (call, follow-up,
    answer), "Fait" closes it and plans the next reminder."""
    from solarpilot.db import repositories as repo
    from solarpilot.output.whatsapp import followup_message, tel_link, wa_link
    kind = ("question" if reason.startswith("Question")
            else "problem" if reason.startswith(("Problème", "Avis client"))
            else "call" if reason.endswith("appeler") else "followup" if reason.startswith("Relancer")
            else "reminder")
    with st.container(border=True, key=f"card_task_{c.id}"):
        left, act, done = st.columns([5, 3, 2], vertical_alignment="center")
        with left:
            with st.container(key=f"name_task_{c.id}"):
                if st.button(theme.plain(c.name), key=f"open_task_{c.id}"):
                    state.open_customer(c.id)
            st.markdown(f'<div class="sp-row-title">{stage_chip(c.status)} {temperature_chip(c)}</div>'
                        f'<div class="sp-muted">{theme.esc(reason)}</div>', unsafe_allow_html=True)
        if kind == "call" and c.phone:
            act.link_button("Appeler", tel_link(c.phone), use_container_width=True)
        elif kind == "followup" and c.phone:
            published = repo.latest_offer(conn, c.id, published_only=True) is not None
            act.link_button("Relancer", wa_link(c.phone, followup_message(c, settings, published)),
                            use_container_width=True)
        elif act.button("Répondre" if kind == "question" else "Ouvrir", key=f"act_task_{c.id}",
                        use_container_width=True):
            state.open_customer(c.id)
        if kind not in ("question", "problem"):  # closed by answering it / by "Problème réglé" in the file
            with done:
                done_menu(conn, c, kind, "Fait", f"done_task_{c.id}")


# ---------- 360° roof photo ----------

PANNELLUM = "https://cdnjs.cloudflare.com/ajax/libs/pannellum/2.5.6/pannellum"


@st.cache_data(max_entries=20, show_spinner=False)
def _pano_src(path: str, modified: float) -> str:
    """The photo as a JPEG data URL, at most 4096 px wide (the limit of most phone screens' graphics)."""
    import base64
    import io
    from PIL import Image
    with Image.open(path) as image:
        image = image.convert("RGB")
        image.thumbnail((4096, 2048))
        buffer = io.BytesIO()
        image.save(buffer, "JPEG", quality=80)
    return "data:image/jpeg;base64," + base64.b64encode(buffer.getvalue()).decode()


def pano(path: str, height: int = 300) -> None:
    """A 360° photo you turn with a finger or the mouse. Without internet: the flat photo."""
    import json
    from pathlib import Path
    import streamlit.components.v1 as components
    src = json.dumps(_pano_src(path, Path(path).stat().st_mtime))
    components.html(
        f'<link rel="stylesheet" href="{PANNELLUM}.css"><script src="{PANNELLUM}.js"></script>'
        f'<div id="pano" style="width:100%;height:{height}px;border-radius:12px;overflow:hidden"></div>'
        f'<script>var src = {src};'
        "if (window.pannellum) { pannellum.viewer('pano', {type: 'equirectangular', panorama: src,"
        " autoLoad: true, compass: false, showZoomCtrl: false}); }"
        " else { document.getElementById('pano').innerHTML = '<img src=\"' + src + '\" style=\"width:100%\">'; }"
        "</script>", height=height + 8)
