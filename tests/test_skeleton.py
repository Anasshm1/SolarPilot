"""Checks that the skeleton is wired correctly."""
from solarpilot.db.connection import get_connection
from solarpilot.output.whatsapp import wa_link
from solarpilot.ui.components import format_dt


def test_database_creates_tables(tmp_path):
    conn = get_connection(tmp_path / "test.db")
    tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    assert {"company", "customer", "offer", "document", "message", "activity", "quota_usage",
            "team_member"} <= tables


def test_format_dt():
    assert format_dt(1312.4) == "1 312,400 DT"


def test_wa_link_adds_tunisia_prefix():
    assert wa_link("98 123 456", "Bonjour").startswith("https://wa.me/21698123456?text=Bonjour")
