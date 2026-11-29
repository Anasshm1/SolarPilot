"""Tableau de bord: is the business moving, and where are files stuck."""
import streamlit as st

from solarpilot.db import repositories as repo
from solarpilot.ui import dashboard, state
from solarpilot.ui.components import nav, page_setup

page_setup("Tableau de bord · SolarPilot")
conn = state.db()
settings = repo.get_settings(conn)
member = state.require_login(conn, settings)
nav(member, settings, "pages/Dashboard.py")

st.title("Tableau de bord")
dashboard.show(conn, member)
