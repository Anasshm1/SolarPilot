"""Dashboard numbers (Tableau de bord), the stage key kept in the timeline, and the devis words in the
messages. The screens themselves are tested through the API (tests/test_api.py)."""
from datetime import date, datetime, timedelta

from solarpilot.config import STUCK_DAYS
from solarpilot.db import metrics
from solarpilot.db import repositories as repo
from solarpilot.db.connection import get_connection
from solarpilot.models import Customer
from solarpilot.output.whatsapp import followup_message, tel_link
from solarpilot.reference import default_settings


def conn():
    return get_connection(":memory:")


def new(c, name: str, status: str = "contact", **fields) -> Customer:
    customer = Customer(None, name, fields.pop("phone", "22123456"), "", "", "Sousse", status=status, **fields)
    repo.save_customer(c, customer)
    return customer


def ago(days: float) -> str:
    return (datetime.now() - timedelta(days=days)).strftime(repo.NOW_FORMAT)


def offer(c, customer_id: int, price: float, days_ago: float = 0) -> None:
    c.execute("INSERT INTO offer (company_id, customer_id, bill_json, usage_json, kwp, panels, price, subsidy,"
              " savings, payback, pdf_path, created_at) VALUES (1, ?, '{}', '[]', 2.2, 4, ?, 0, 60, 5, '', ?)",
              (customer_id, price, ago(days_ago)))
    c.commit()


def move(c, customer_id: int, status: str, days_ago: float = 0, reason: str | None = None) -> None:
    """Change the stage, as if it had happened `days_ago` days ago."""
    repo.update_status(c, customer_id, status, reason)
    c.execute("UPDATE activity SET created_at=? WHERE id=(SELECT MAX(id) FROM activity WHERE customer_id=?)",
              (ago(days_ago), customer_id))
    c.execute("UPDATE customer SET stage_since=? WHERE id=?", (ago(days_ago), customer_id))
    c.commit()


# ---------- the stage key in the timeline ----------

def test_stage_change_keeps_the_stage_key():
    c = conn()
    ali = new(c, "Ali")
    repo.update_status(c, ali.id, "offer_sent")
    row = c.execute("SELECT stage, text FROM activity WHERE customer_id=? AND kind='stage'", (ali.id,)).fetchone()
    assert (row["stage"], row["text"]) == ("offer_sent", "Étape : Devis envoyé")


def test_old_stage_lines_get_their_key(tmp_path):
    path = tmp_path / "old.db"
    c = get_connection(path)
    ali = new(c, "Ali")
    for text in ("Étape : Offre envoyée", "Étape : Signé", "Étape : Perdu (Trop cher)", "Note sans étape"):
        c.execute("INSERT INTO activity (company_id, customer_id, kind, text, actor, created_at)"
                  " VALUES (1, ?, ?, ?, '', '2026-01-05 10:00:00')",
                  (ali.id, "stage" if text.startswith("Étape") else "note", text))
    c.commit()
    c.close()
    c = get_connection(path)                                    # opening the database upgrades it
    found = [r[0] for r in c.execute("SELECT stage FROM activity WHERE customer_id=? AND kind<>'created'"
                                     " ORDER BY id", (ali.id,))]
    assert found == ["offer_sent", "signed", "lost", None]


# ---------- dashboard numbers ----------

def test_activity_counts_the_period_and_the_one_before():
    c = conn()
    recent = new(c, "Contact récent", salesperson="Sami")
    old = new(c, "Contact ancien", salesperson="Rania")
    c.execute("UPDATE customer SET created_at=? WHERE id=?", (ago(40), old.id))
    offer(c, recent.id, 9000)
    offer(c, recent.id, 9500)                                   # a second devis counts again
    offer(c, old.id, 7000, days_ago=40)
    move(c, recent.id, "offer_sent")
    move(c, recent.id, "signed", days_ago=1)
    move(c, old.id, "offer_sent", days_ago=39)
    move(c, old.id, "signed", days_ago=35)
    period = metrics.Period(30, datetime.now() + timedelta(minutes=1))

    now = metrics.activity(c, period)
    assert (now.contacts, now.offers, now.signed, now.signed_amount) == (1, 2, 1, 9500)   # latest devis price
    before = metrics.activity(c, period.before())
    assert (before.contacts, before.offers, before.signed, before.signed_amount) == (1, 1, 1, 7000)
    assert metrics.activity(c, period, who="Rania").empty                                 # one salesperson
    assert metrics.activity(c, period, who="Sami").signed == 1


def test_pipeline_money_waiting_and_stuck_files():
    c = conn()
    a = new(c, "Attend réponse")
    move(c, a.id, "offer_sent", days_ago=2)
    offer(c, a.id, 8000)
    late = new(c, "Papiers en retard")
    move(c, late.id, "signed", days_ago=STUCK_DAYS["signed"] + 1)
    fresh = new(c, "Papiers récents")
    move(c, fresh.id, "signed", days_ago=STUCK_DAYS["signed"] - 1)
    done = new(c, "Installé")
    move(c, done.id, "installed", days_ago=3)
    offer(c, done.id, 12000)

    counts = dict(metrics.pipeline(c))
    assert (counts["offer_sent"], counts["signed"], counts["installed"], counts["lost"]) == (1, 2, 1, 0)
    assert metrics.at_stage(c, "offer_sent") == (1, 8000)
    assert metrics.at_stage(c, "installed") == (1, 12000)
    stuck = {key: [x.name for x in people] for key, _, people in metrics.stuck(c)}
    assert stuck["signed"] == ["Papiers en retard"] and stuck["installed"] == []


def test_sources_losses_team_and_delays():
    c = conn()
    web = new(c, "Visiteur", source="Site web", salesperson="Sami")
    visit = new(c, "Voisin", source="Visite")
    move(c, web.id, "signed", days_ago=20)
    move(c, web.id, "file_complete", days_ago=15)
    move(c, web.id, "submitted", days_ago=10)
    move(c, visit.id, "lost", days_ago=5, reason="Trop cher")
    period = metrics.Period(30, datetime.now() + timedelta(minutes=1))

    sources = {s: (a.contacts, a.signed) for s, a in metrics.by_source(c, period)}
    assert sources == {"Site web": (1, 1), "Visite": (1, 0)}
    assert metrics.losses(c, period) == [("Trop cher", 1)]
    team = {n: a.signed for n, a in metrics.by_salesperson(c, period)}
    assert team == {"Sami": 1, "": 0}
    (a1, b1, avg1, n1), (_, _, avg2, n2) = metrics.delays(c)
    assert (a1, b1, n1, round(avg1)) == ("signed", "submitted", 1, 10)
    assert (avg2, n2) == (None, 0)                              # nobody installed yet


def test_empty_company_has_zeros_everywhere():
    c = conn()
    period = metrics.Period(30, datetime.now())
    assert metrics.activity(c, period).empty
    assert all(n == 0 for _, n in metrics.pipeline(c))
    assert metrics.by_source(c, period) == [] and metrics.losses(c, period) == []
    assert all(avg is None for *_, avg, _ in metrics.delays(c))


def test_messages_use_the_word_devis_and_the_link_only_once_published():
    c = new(conn(), "Ali Devis")
    assert "devis" in followup_message(c, default_settings(), published=True)
    assert c.token in followup_message(c, default_settings(), published=True)
    assert c.token not in followup_message(c, default_settings(), published=False)   # the devis is not there yet
    for typed in ("22 123 456", "+216 22 123 456", "00216 22 123 456"):
        assert tel_link(typed) == "tel:+21622123456", typed
