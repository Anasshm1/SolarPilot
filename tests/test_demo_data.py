"""The demo data covers every stage, fills "Aujourd'hui", and is removed completely. No AI call."""
import io
import zipfile

from scripts.demo_data import DEMO_COMPANY, MARK, create, remove
from solarpilot.core import stages
from solarpilot.db import repositories as repo
from solarpilot.db.connection import get_connection
from solarpilot.files import file_zip


def test_demo_data_covers_every_stage_and_is_removed(tmp_path):
    conn = get_connection(tmp_path / "demo.db")
    made = create(conn)
    assert {c.status for c in made.values()} == set(stages.BY_KEY)          # every stage, Perdu too
    assert all(c.phone.startswith("00") for c in made.values())             # fake numbers

    reasons = {reason for _, reason in repo.today_tasks(conn)}
    assert {"Question du client en attente", "Nouveau contact chaud : appeler", "Visiter le toit",
            "Relancer : devis sans réponse"} <= reasons

    leila = made["Leila Saïdi"]
    names = zipfile.ZipFile(io.BytesIO(file_zip(conn, leila, repo.get_settings(conn)))).namelist()
    assert len([n for n in names if n[:2] in ("01", "02", "03", "04", "05")]) == 5   # the 5 official documents
    walid = repo.list_messages(conn, made["Walid Hammami"].id)
    assert [m["sender"] for m in walid] == ["customer", "agent", "installer", "customer", "agent"]
    assert "municipalité" in walid[-1]["body"]
    assert repo.get_settings(conn).company_name == DEMO_COMPANY

    assert remove(conn) == len(made)
    assert conn.execute("SELECT COUNT(*) FROM customer WHERE notes=?", (MARK,)).fetchone()[0] == 0
    assert conn.execute("SELECT COUNT(*) FROM activity").fetchone()[0] == 0
    assert repo.get_settings(conn).company_name != DEMO_COMPANY
