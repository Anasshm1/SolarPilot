"""Tableau de bord page: is the business moving, and where are files stuck. Read only.

A salesperson sees their own customers; the responsable sees the whole company and the team.
One filter (the period) above everything; every number is written, never color alone.
"""
from datetime import datetime

import streamlit as st

from solarpilot.db import metrics
from solarpilot.formatting import days_since, format_dt_round
from solarpilot.models import Member
from solarpilot.ui import theme
from solarpilot.ui.components import STATUS_LABELS, customer_row

PERIODS = {"30 jours": 30, "90 jours": 90, "12 mois": 365}
PERIOD_TEXT = {30: "Sur les 30 derniers jours, comparé aux 30 jours d'avant.",
               90: "Sur les 90 derniers jours, comparé aux 90 jours d'avant.",
               365: "Sur les 12 derniers mois, comparé aux 12 mois d'avant."}
STUCK_TEXT = {"signed": "Papiers pas complets", "file_complete": "Dossier complet, pas encore déposé",
              "submitted": "À la STEG", "installed": "Installé, pas encore payé"}


def _delta(now: float, before: float, money: bool = False) -> tuple[str, str]:
    """Signed difference with the period before, and its direction (more is better here)."""
    diff = now - before
    if abs(diff) < 0.5:
        return "Comme avant", "flat"
    size = format_dt_round(abs(diff)) if money else f"{abs(diff):.0f}"
    return f"{'+' if diff > 0 else '−'}{size} par rapport à avant", "up" if diff > 0 else "down"


def _percent(part: int, whole: int) -> str:
    return f"{100 * part / whole:.0f} %" if whole else "—"


def show(conn, member: Member) -> None:
    who = None if member.is_owner else member.name
    label = st.radio("Période", list(PERIODS), horizontal=True, label_visibility="collapsed", key="dash_period")
    period = metrics.Period(PERIODS[label], datetime.now())
    now, before = metrics.activity(conn, period, who), metrics.activity(conn, period.before(), who)

    signed_delta, signed_kind = _delta(now.signed, before.signed)
    theme.show(theme.kpis([
        ("Nouveaux contacts", str(now.contacts), *_delta(now.contacts, before.contacts)),
        ("Devis faits", str(now.offers), *_delta(now.offers, before.offers)),
        ("Signés", str(now.signed),
         f"{_percent(now.signed, now.offers)} des devis<br>{signed_delta}", signed_kind),
        ("Montant signé", format_dt_round(now.signed_amount), *_delta(now.signed_amount, before.signed_amount, True)),
    ]))
    st.caption(PERIOD_TEXT[period.days] + ("" if who is None else " Vos clients seulement."))

    tab_main, tab_detail = st.tabs(["Vue d'ensemble", "Détails"])
    with tab_main:
        left, right = st.columns(2, gap="large")
        with left:
            theme.section("Où en sont les clients")
            theme.show(theme.bars([(STATUS_LABELS[key], n) for key, n in metrics.pipeline(conn, who)], "clients"))
            offers_n, offers_dt = metrics.at_stage(conn, "offer_sent", who)
            installed_n, installed_dt = metrics.at_stage(conn, "installed", who)
            st.caption(f"Devis en attente de réponse : {offers_n} · {format_dt_round(offers_dt)}  \n"
                       f"Installés, pas encore payés : {installed_n} · {format_dt_round(installed_dt)}")

        with right:
            theme.section("À débloquer")
            blocked = [(key, days, people) for key, days, people in metrics.stuck(conn, who) if people]
            if not blocked:
                theme.show(theme.chip("Aucun dossier bloqué", "ok"))
            for key, days, people in blocked:
                with st.expander(f"{STUCK_TEXT[key]} depuis plus de {days} j · {len(people)}"):
                    for c in people:
                        customer_row(c, f"Depuis {days_since(c.stage_since)} j · {c.salesperson or 'non attribué'}",
                                     f"stuck_{key}")

    with tab_detail:
        left, right = st.columns(2, gap="large")
        with left:
            theme.section("D'où viennent les clients")
            sources = metrics.by_source(conn, period, who)
            if sources:
                theme.show(theme.table(["Source", "Contacts", "Devis", "Signés"],
                                       [[s or "Non renseignée", a.contacts, a.offers, a.signed] for s, a in sources]))
            else:
                st.caption("Rien sur cette période.")

            theme.section("Pourquoi on perd des clients")
            lost = metrics.losses(conn, period, who)
            if lost:
                theme.show(theme.bars(lost, "clients"))
            else:
                st.caption("Aucun client perdu sur cette période.")

        with right:
            if who is None:
                team = metrics.by_salesperson(conn, period)
                if team:
                    theme.section("Équipe")
                    theme.show(theme.table(["Commercial", "Contacts", "Devis", "Signés", "Montant"],
                                           [[n or "Non attribué", a.contacts, a.offers, a.signed,
                                             format_dt_round(a.signed_amount)] for n, a in team]))

            known = [(a, b, avg, n) for a, b, avg, n in metrics.delays(conn, who) if avg is not None]
            if known:
                theme.section("Délais moyens (12 derniers mois)")
                theme.show(theme.table(["Étapes", "Jours", "Dossiers"],
                                       [[f"{STATUS_LABELS[a]} → {STATUS_LABELS[b]}", f"{avg:.0f}", n]
                                        for a, b, avg, n in known]))

        st.caption("Signés : clients passés à « Signé » sur la période. Montant : prix de leur dernier devis.")
