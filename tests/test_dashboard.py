"""Dashboard numbers (Accueil > Tableau de bord), the stage key kept in the timeline, and the new
CRM screens: text typed by customers stays text, the right main button at each step, devis words."""
import time
from datetime import date, datetime, timedelta

from streamlit.testing.v1 import AppTest

from solarpilot.config import STUCK_DAYS
from solarpilot.db import metrics
from solarpilot.db import repositories as repo
from solarpilot.db.connection import get_connection
from solarpilot.models import Customer, Member
from solarpilot.output.whatsapp import followup_message, tel_link
from solarpilot.reference import default_settings
from solarpilot.ui.state import db

TIMEOUT = 30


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


# ---------- screens ----------

def member(name: str, role: str) -> Member:
    for m in repo.list_members(db()):
        if m.name == name:
            return m
    return repo.add_member(db(), name, role, "motdepasse")


def crm(page: str, who: Member) -> AppTest:
    at = AppTest.from_file("app.py", default_timeout=TIMEOUT)    # the real entry: page links need it
    if page != "app.py":
        at.switch_page(page)
    at.session_state["member_id"] = who.id
    at.session_state["password_stamp"] = who.password_stamp
    at.session_state["login_at"] = time.time()
    return at


def test_dashboard_tab_for_the_responsable_and_for_a_salesperson():
    boss, sales = member("Chef Tableau", "owner"), member("Vendeur Tableau", "sales")
    x = new(db(), "Client Tableau", salesperson="Vendeur Tableau")
    repo.update_status(db(), x.id, "offer_sent")
    home = crm("pages/Dashboard.py", boss).run()
    assert not home.exception and home.title[0].value == "Tableau de bord"
    texts = " ".join(m.value for m in home.markdown)
    for words in ("Nouveaux contacts", "Devis faits", "Montant signé", "Où en sont les clients", "Équipe"):
        assert words in texts, words
    mine = crm("pages/Dashboard.py", sales).run()
    assert not mine.exception
    assert "Équipe" not in " ".join(m.value for m in mine.markdown)          # the team table: responsable only


def test_text_typed_by_customers_stays_text_in_the_crm():
    boss = member("Chef Sécurité", "owner")
    bad = new(db(), '<img src=x onerror="alert(1)"> Pirate')
    repo.add_message(db(), bad.id, "customer", "<script>alert('x')</script> combien ?", needs_installer=True)
    home = crm("app.py", boss).run()
    assert any("Pirate" in b.label for b in home.button)                    # task row: the name is a button label
    assert not any("<img" in m.value for m in home.markdown if m.allow_html)
    clients = crm("pages/Customer_list.py", boss).run()
    rows = [m.value for m in clients.markdown if "Pirate" in m.value]
    assert rows and all(m.allow_html for m in clients.markdown if "Pirate" in m.value)
    assert all("<img" not in r and "&lt;img" in r for r in rows)
    page = crm("pages/Customer.py", boss)
    page.session_state["customer_id"] = bad.id
    page.run()
    # HTML pieces (bubbles) carry escaped text; plain markdown (timeline) never renders HTML at all
    html_parts = [m.value for m in page.markdown if m.allow_html and "combien" in m.value]
    assert html_parts and all("<script>" not in b and "&lt;script&gt;" in b for b in html_parts)


def test_customer_page_main_button_follows_the_step():
    boss = member("Chef Étapes", "owner")
    contact = new(db(), "Contact Étape")
    page = crm("pages/Customer.py", boss)
    page.session_state["customer_id"] = contact.id
    page.run()
    labels = [b.label for b in page.button]
    assert "Faire un devis" in labels and not any(label.startswith("Passer à") for label in labels)
    assert [t.label for t in page.tabs] == ["Documents 0/5", "Messages", "Historique", "Infos"]
    signed = new(db(), "Signé Étape", status="signed")
    page = crm("pages/Customer.py", boss)
    page.session_state["customer_id"] = signed.id
    page.run()
    assert "Passer à « Dossier complet »" in [b.label for b in page.button]


def test_devis_screen_and_messages_use_the_word_devis():
    boss = member("Chef Devis", "owner")
    at = crm("pages/Offer.py", boss).run()
    assert not at.exception and at.title[0].value == "Devis"
    c = new(conn(), "Ali Devis")
    assert "devis" in followup_message(c, default_settings(), published=True)
    assert c.token in followup_message(c, default_settings(), published=True)
    assert c.token not in followup_message(c, default_settings(), published=False)   # the devis is not there yet
    for typed in ("22 123 456", "+216 22 123 456", "00216 22 123 456"):
        assert tel_link(typed) == "tel:+21622123456", typed


def test_zero_is_written_in_tables():
    from solarpilot.ui import theme
    assert theme.esc(0) == "0" and theme.esc(None) == ""
    assert '<td class="sp-num">0</td>' in theme.table(["Source", "Devis"], [["Site web", 0]])


def test_typed_text_is_shown_as_written():
    from solarpilot.ui import theme
    assert theme.plain("500$ ou [clic](http://x) *gras*") == r"500\$ ou \[clic\]\(http://x\) \*gras\*"


def test_call_done_button_closes_the_task():
    boss = member("Chef Appel", "owner")
    contact = new(db(), "Contact Appel")
    page = crm("pages/Customer.py", boss)
    page.session_state["customer_id"] = contact.id
    page.run()
    page.button(key=f"done_{contact.id}_0").click().run()                  # "Appel fait" > "Pas de rappel"
    assert not page.exception
    assert contact.id not in [c.id for c, _ in repo.today_tasks(db())]
    assert repo.get_customer(db(), contact.id).next_action == ""


def test_done_from_home_plans_the_next_reminder_in_the_calendar():
    boss = member("Chef Rappel", "owner")
    contact = new(db(), "Contact Rappel", phone="22111222")
    home = crm("app.py", boss).run()
    home.button(key=f"done_task_{contact.id}_1").click().run()             # "Fait" > "Demain"
    assert not home.exception
    saved = repo.get_customer(db(), contact.id)
    assert (saved.next_action, saved.next_action_date) == ("Rappeler", date.today() + timedelta(days=1))
    assert contact.id not in [c.id for c, _ in repo.today_tasks(db())]
    agenda = [m.value for m in home.markdown if "Contact Rappel" in m.value and "Rappeler" in m.value]
    assert agenda                                                           # listed under the calendar


def test_step_change_offers_to_tell_the_client():
    boss = member("Chef Prévenir", "owner")
    signed = new(db(), "Client Prévenir", status="signed")
    page = crm("pages/Customer.py", boss)
    page.session_state["customer_id"] = signed.id
    page.run()
    next(b for b in page.button if b.label.startswith("Passer à")).click().run()
    assert not page.exception and "Dossier complet" in page.success[0].value


def space(c: Customer) -> AppTest:
    at = AppTest.from_file("pages/Client.py", default_timeout=TIMEOUT)
    at.query_params["t"] = c.token
    at.session_state["space_open"] = c.id                 # access code already typed
    return at.run()


def test_customer_space_bubbles_keep_typed_text_as_text():
    c = new(db(), "Client Bulle", status="signed")
    repo.add_message(db(), c.id, "customer", "<script>alert('x')</script> et 500$ ?")
    at = space(c)
    bubbles = [m.value for m in at.markdown if m.allow_html and "500" in m.value]
    assert not at.exception and bubbles
    assert all("<script>" not in b and "&lt;script&gt;" in b for b in bubbles)


def test_customer_space_lost_and_finished_projects():
    lost = space(new(db(), "Client Arrêté", status="lost"))
    assert not lost.exception and any("Projet arrêté" in m.value for m in lost.markdown)
    paid = space(new(db(), "Client Terminé", status="paid"))
    texts = " ".join(m.value for m in paid.markdown)
    assert not paid.exception and "Étape 7 sur 7" in texts and "Ensuite" not in texts
