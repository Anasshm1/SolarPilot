"""All clients: find one fast (search, step, mine), the hottest and most urgent first."""
import streamlit as st

from solarpilot.core import stages
from solarpilot.db import repositories as repo
from solarpilot.formatting import days_since
from solarpilot.ui import state
from solarpilot.ui.components import (STATUS_LABELS, TEMPERATURE_ORDER, customer_row, nav, new_contact_button,
                                      new_contact_form, page_setup)

page_setup("Clients · SolarPilot")
conn = state.db()
settings = repo.get_settings(conn)
member = state.require_login(conn, settings)
nav(member, settings, "pages/Customer_list.py")

# The filters stay set when you open a client and come back: Streamlit forgets the state of a widget
# that is not on the screen, so each value is also kept under a key of its own.
saved = state.get("clients_filters") or {"search": "", "stage": "all", "mine": not member.is_owner}
for name, value in saved.items():
    st.session_state.setdefault(f"clients_{name}", value)

with st.container(key="line_title"):
    head, action = st.columns([3, 2], vertical_alignment="center")
    head.title(f"Clients ({len(repo.list_customers(conn))})")
    new_contact_button(action)
new_contact_form(conn, settings, member)
search = st.text_input("Rechercher", placeholder="Rechercher : nom, téléphone, réf. STEG",
                       label_visibility="collapsed", key="clients_search")
with st.container(key="pair_filters"):
    f1, f2 = st.columns(2, vertical_alignment="center")
    stage_filter = f1.selectbox("Étape", ["all", *stages.KEYS, "lost"], label_visibility="collapsed",
                                format_func=lambda k: "Toutes les étapes" if k == "all" else STATUS_LABELS[k],
                                key="clients_stage")
    mine = f2.toggle("Mes clients", key="clients_mine")
state.put("clients_filters", {"search": search, "stage": stage_filter, "mine": mine})

customers = repo.list_customers(conn, None if stage_filter == "all" else stage_filter, search.strip(),
                               member.name if mine else "")
customers.sort(key=lambda c: (c.status in stages.FINISHED, TEMPERATURE_ORDER.get(c.temperature, 2),
                              -days_since(c.stage_since)))
if not customers:
    st.caption("Aucun client ne correspond. Changez la recherche, ou créez un client.")
for c in customers:
    detail = f"Depuis {days_since(c.stage_since)} j · {c.salesperson or 'non attribué'}"
    if c.next_action:
        detail += f" · {c.next_action}"
    customer_row(c, detail, "list")
