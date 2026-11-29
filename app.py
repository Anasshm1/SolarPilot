"""CRM home, "Aujourd'hui": the day's work first. Clients and the dashboard are one tap away in the navigation."""
from datetime import date, datetime, timedelta

import streamlit as st

from solarpilot.config import DOCUMENT_RETENTION_DAYS, FOLLOW_UP_DAYS
from solarpilot.core import stages
from solarpilot.db import metrics
from solarpilot.db import repositories as repo
from solarpilot.files import purge_old_data
from solarpilot.formatting import format_dt_round
from solarpilot.network import site_url
from solarpilot.ui import state, theme
from solarpilot.ui.components import customer_row, nav, new_contact_actions, page_setup, task_row

DAYS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]
MONTHS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre",
          "novembre", "décembre"]

page_setup("Aujourd'hui · SolarPilot")
conn = state.db()
settings = repo.get_settings(conn)
member = state.require_login(conn, settings)
if repo.use_quota(conn, "daily_cleanup", 1):          # once a day: delete old personal data
    purge_old_data(conn, DOCUMENT_RETENTION_DAYS)
nav(member, settings, "app.py")

today = date.today()
st.title("Aujourd'hui")
st.caption(f"{DAYS[today.weekday()].capitalize()} {today.day} {MONTHS[today.month - 1]} · "
           f"{settings.company_name} · [Voir mon site]({site_url()})")

# ---------- the day in four numbers ----------
tasks = repo.today_tasks(conn, FOLLOW_UP_DAYS)
days = [today - timedelta(days=today.weekday()) + timedelta(days=i) for i in range(14)]   # from Monday
week_end = days[6]
planned = [c for c in repo.list_customers(conn) if c.next_action and c.next_action_date
           and days[0] <= c.next_action_date <= days[-1] and c.status not in stages.FINISHED]
who = None if member.is_owner else member.name
waiting_n, waiting_dt = metrics.at_stage(conn, "offer_sent", who)
blocked = sum(len(people) for _, _, people in metrics.stuck(conn, who))
signed = metrics.activity(conn, metrics.Period(30, datetime.now()), who).signed
scope = "équipe" if who is None else "vos clients"
theme.show(theme.kpis([
    ("Devis en attente", str(waiting_n), format_dt_round(waiting_dt), "flat"),
    ("Dossiers bloqués", str(blocked), "détail : Tableau de bord" if blocked else "aucun", "flat"),
    ("Signés", str(signed), f"30 derniers jours · {scope}", "flat"),
    ("Rappels cette semaine", str(sum(1 for c in planned if c.next_action_date <= week_end)),
     "voir l'agenda en bas", "flat"),
]))

new_contact_actions(conn, settings, member)

# ---------- the work ----------
theme.section(f"À traiter ({len(tasks)})")
if not tasks:
    st.caption("Rien à traiter aujourd'hui. Les nouveaux contacts et les rappels arrivent ici.")
for c, reason in tasks:
    task_row(conn, settings, c, reason)

# ---------- calendar: this week and the next ----------
theme.section("Agenda")
by_day = {d: [c for c in planned if c.next_action_date == d] for d in days}
theme.show(theme.calendar(days, {d: [c.name for c in cs] for d, cs in by_day.items()}, today))
coming = [(d, cs) for d, cs in by_day.items() if d > today and cs]
if not coming:
    st.caption("Aucun rappel prévu ces deux semaines. Ajoutez-en avec « Fait » ou depuis une fiche client.")
for d, cs in coming:
    st.markdown(f"**{DAYS[d.weekday()].capitalize()} {d.day} {MONTHS[d.month - 1]}**")
    for c in cs:
        customer_row(c, c.next_action, "agenda")
