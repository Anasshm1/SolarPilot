"""CRM data layer: customers, stages, timeline, tasks, messages, documents, team accounts,
companies, ZIP of the file, links, PDF, WhatsApp."""
import io
import sqlite3
import zipfile
from datetime import date, datetime, timedelta

import pytest

from solarpilot import config, network
from solarpilot.core import stages
from solarpilot.core.offer import build_offers
from solarpilot.db import repositories as repo
from solarpilot.db.connection import get_connection
from solarpilot.files import file_zip
from solarpilot.formatting import clean_phone, first_name, format_dt, format_dt_round
from solarpilot.models import BillData, Customer, DocumentCheck
from solarpilot.output.offer_pdf import build_offer_pdf
from solarpilot.output.whatsapp import offer_message, space_link, stage_message, wa_link
from solarpilot.reference import default_settings


def bill() -> BillData:
    return BillData.from_json({"is_steg_bill": True, "complete": True, "steg_ref": "123456789",
                               "period_start": "2022-08-09", "period_end": "2022-10-06",
                               "electricity_kwh": 400, "power_kva": 4, "amount_to_pay_dt": 92})


def conn():
    return get_connection(":memory:")


def new(c, name="Ali", status="offer_sent", **fields) -> Customer:
    customer = Customer(None, name, fields.pop("phone", "22123456"), "", "", "Sousse", status=status, **fields)
    repo.save_customer(c, customer)
    return customer


def set_time(c, customer_id, column, days_ago):
    moment = (datetime.now() - timedelta(days=days_ago)).strftime(repo.NOW_FORMAT)
    c.execute(f"UPDATE customer SET {column}=? WHERE id=?", (moment, customer_id))


# ---------- customers and stages ----------

def test_customer_crud_and_status():
    c = conn()
    ali = new(c)
    assert repo.get_customer(c, ali.id).status == "offer_sent"
    repo.update_status(c, ali.id, "lost", "Trop cher")
    got = repo.get_customer(c, ali.id)
    assert (got.status, got.lost_reason) == ("lost", "Trop cher")
    assert [x.name for x in repo.list_customers(c, search="Al")] == ["Ali"]
    assert repo.list_customers(c, status="signed") == []


def test_unknown_stage_is_refused():
    c = conn()
    ali = new(c)
    with pytest.raises(ValueError):
        repo.update_status(c, ali.id, "anme_file")


def test_every_action_is_in_the_timeline():
    c = conn()
    ali = new(c, status="contact", source="Facebook")
    repo.update_status(c, ali.id, "offer_sent")
    repo.add_note(c, ali.id, "Toit en terrasse")
    repo.set_next_action(c, ali.id, "Appeler", date.today())
    texts = [row["text"] for row in repo.timeline(c, ali.id)]
    assert texts[0].startswith("Prochaine action : Appeler")           # newest first
    assert "Toit en terrasse" in texts
    assert "Étape : Devis envoyé" in texts
    assert texts[-1] == "Client créé (source : Facebook)"


def test_new_customer_gets_a_private_link():
    c = conn()
    ali, sami = new(c), new(c, "Sami")
    assert len(ali.token) >= 16 and ali.token != sami.token
    assert repo.get_customer_by_token(c, ali.token).id == ali.id
    assert repo.get_customer_by_token(c, "") is None
    assert repo.get_customer_by_token(c, "short") is None
    assert repo.get_customer_by_token(c, "x" * 22) is None
    assert space_link(ali).endswith(f"/Client?t={ali.token}")


def test_companies_are_separated():
    c = conn()
    c.execute("INSERT INTO company (id, name, slug) VALUES (2, 'Autre', 'autre')")
    other = new(c, "Client de l'autre", company_id=2, status="contact")
    mine = new(c, "Mon client")
    assert [x.name for x in repo.list_customers(c)] == ["Mon client"]
    assert [x.name for x in repo.list_customers(c, company_id=2)] == ["Client de l'autre"]
    with pytest.raises(KeyError):
        repo.get_customer(c, other.id)                                  # company 1 cannot open it
    assert repo.get_customer(c, other.id, company_id=2).name == "Client de l'autre"
    assert all(t[0].id != other.id for t in repo.today_tasks(c))
    repo.add_note(c, other.id, "note")
    assert repo.timeline(c, other.id)[0]["company_id"] == 2             # copied from the customer
    assert mine.company_id == 1


def test_next_stage_and_progress():
    assert stages.next_stage("contact").key == "offer_sent"
    assert stages.next_stage("submitted").key == "installed"
    assert stages.next_stage("paid") is None and stages.next_stage("lost") is None
    assert stages.progress("contact") == (1, len(stages.STAGES))
    assert stages.progress("lost")[0] == 0
    assert stages.get("paid").label_for_customer == "Terminé"


# ---------- today's tasks ----------

def test_today_tasks_order():
    c = conn()
    hot = new(c, "Chaud", status="contact", temperature="hot")
    late = new(c, "En retard", status="signed")
    repo.set_next_action(c, late.id, "Récupérer le contrat", date.today() - timedelta(days=1))
    question = new(c, "Question", status="submitted")
    repo.add_message(c, question.id, "customer", "Où en est mon dossier ?", needs_installer=True)
    follow = new(c, "Relance")
    set_time(c, follow.id, "last_contact_at", 4)
    plain = new(c, "Contact", status="contact")
    later = new(c, "Plus tard", status="signed")
    repo.set_next_action(c, later.id, "Visite", date.today() + timedelta(days=2))

    tasks = repo.today_tasks(c)
    assert [t[0].name for t in tasks] == ["Question", "Chaud", "En retard", "Contact", "Relance"]
    assert tasks[2][1] == "Récupérer le contrat (en retard)"
    repo.complete_next_action(c, late.id)
    assert "En retard" not in [t[0].name for t in repo.today_tasks(c)]
    assert repo.get_customer(c, late.id).next_action == ""
    assert plain.id and later.id


def test_follow_up_after_3_days():
    c = conn()
    old, _ = new(c, "Old"), new(c, "New")
    set_time(c, old.id, "last_contact_at", 4)
    assert [x.name for x in repo.customers_to_follow_up(c, 3)] == ["Old"]
    repo.touch(c, old.id)
    assert repo.customers_to_follow_up(c, 3) == []


# ---------- messages ----------

def test_installer_reply_closes_the_question():
    c = conn()
    ali = new(c, status="signed")
    repo.add_message(c, ali.id, "customer", "Quand vient le technicien ?", needs_installer=True)
    assert [x.name for x in repo.customers_waiting_answer(c)] == ["Ali"]
    repo.add_message(c, ali.id, "installer", "Mardi matin.")
    assert repo.customers_waiting_answer(c) == []
    assert [m["sender"] for m in repo.list_messages(c, ali.id)] == ["customer", "installer"]
    with pytest.raises(ValueError):
        repo.add_message(c, ali.id, "robot", "x")


# ---------- documents ----------

def test_document_checklist():
    c = conn()
    ali = new(c, status="signed")
    repo.save_document(c, ali.id, DocumentCheck("cin", "ok"), "a.jpg")
    repo.save_document(c, ali.id, DocumentCheck("contract", "warning", "à vérifier"), "b.pdf", sent_by="customer")
    status = repo.document_status(c, ali.id, ["cin", "contract", "photos"])
    assert status == {"cin": "ok", "contract": "warning", "photos": "missing"}
    assert "par le client" in repo.timeline(c, ali.id)[0]["text"]


def test_installer_reviews_documents():
    c = conn()
    ali = new(c, status="signed")
    first = repo.save_document(c, ali.id, DocumentCheck("cin", "warning"), "a.jpg", sent_by="customer")
    repo.review_document(c, first, ok=True)
    second = repo.save_document(c, ali.id, DocumentCheck("cin", "warning"), "b.jpg", sent_by="customer")
    repo.review_document(c, second, ok=False)
    bill_doc = repo.save_document(c, ali.id, DocumentCheck("steg_bill", "warning"), "c.jpg", sent_by="customer")
    repo.review_document(c, bill_doc, ok=False)
    status = repo.document_status(c, ali.id, ["cin", "steg_bill", "photos"])
    assert status == {"cin": "ok", "steg_bill": "rejected", "photos": "missing"}   # refused copy keeps the valid one
    assert repo.timeline(c, ali.id)[0]["text"] == "Document refusé : Facture STEG récente"
    with pytest.raises(KeyError):
        repo.review_document(c, bill_doc, ok=True, company_id=2)                   # other company


def test_whole_file_as_a_zip(tmp_path):
    c = conn()
    ali = new(c, "Ali Ben Salah", status="signed")
    ali.steg_ref = "123456789"
    repo.save_customer(c, ali)

    def add(name, data, doc_type, status):
        path = tmp_path / name
        path.write_bytes(data)
        repo.save_document(c, ali.id, DocumentCheck(doc_type, status), str(path), sent_by="customer")

    add("a.jpg", b"front", "cin", "ok")
    add("b.jpg", b"back", "cin", "ok")                       # both sides of the ID card
    add("c.pdf", b"%PDF-1.4", "steg_bill", "rejected")       # refused: left out
    add("d.jpg", b"roof", "photos", "warning")               # not checked yet: left out
    add("e.pdf", b"%PDF-1.4", "contract", "ok")
    add("f.jpg", b"bill", "steg_bill", "ok")                 # extra document: after the official list
    settings = default_settings()
    usage, offers = build_offers(bill(), settings)
    pdf = build_offer_pdf(ali, usage, offers, settings, out_dir=tmp_path)
    repo.save_offer(c, ali.id, bill(), usage, offers[-1], str(pdf))

    z = zipfile.ZipFile(io.BytesIO(file_zip(c, ali, settings)))
    assert sorted(z.namelist()) == ["00_Recapitulatif.txt", "02_CIN_1.jpg", "02_CIN_2.jpg",
                                    "03_Contrat_PROSOL.pdf", "06_Facture_STEG.jpg", "08_Devis.pdf"]
    assert z.read("02_CIN_2.jpg") == b"back"
    summary = z.read("00_Recapitulatif.txt").decode("utf-8-sig")
    assert "123456789" in summary and "Demande de raccordement (FM0) : manquant" in summary


# ---------- team accounts ----------

def test_team_accounts():
    c = conn()
    assert not repo.has_accounts(c)
    boss = repo.add_first_owner(c, "Nadia", "soleil2026")
    with pytest.raises(ValueError):
        repo.add_first_owner(c, "Intrus", "motdepasse")                          # only on first use
    sami = repo.add_member(c, "Sami", "sales", "sami2026")
    with pytest.raises(ValueError):
        repo.add_member(c, "SAMI", "sales", "autre2026")                         # name already used
    with pytest.raises(ValueError):
        repo.add_member(c, "Amine", "sales", "123")                              # password too short
    stored = c.execute("SELECT password_hash FROM team_member WHERE id=?", (sami.id,)).fetchone()[0]
    assert "sami2026" not in stored                                              # never in clear
    assert repo.login(c, sami.id, "sami2026").name == "Sami"
    assert repo.login(c, sami.id, "Sami2026") is None
    assert repo.login(c, boss.id, "sami2026") is None                            # each their own
    assert [m.name for m in repo.list_members(c)] == ["Nadia", "Sami"] and boss.is_owner

    repo.set_member_password(c, sami.id, "nouveau2026")
    assert repo.get_member(c, sami.id).password_stamp != sami.password_stamp     # old sessions end
    repo.set_member_active(c, sami.id, False)
    assert repo.login(c, sami.id, "nouveau2026") is None                         # deactivated
    assert repo.team_names(c) == ["Nadia"]
    with pytest.raises(ValueError):
        repo.set_member_active(c, boss.id, False)                                # last responsable
    assert repo.get_member(c, sami.id, company_id=2) is None                     # other company


def test_timeline_says_who_did_it():
    c = conn()
    ali = new(c)
    repo.set_actor("Sami")
    try:
        repo.update_status(c, ali.id, "signed")
    finally:
        repo.set_actor("")
    repo.add_note(c, ali.id, "Sans auteur")
    rows = repo.timeline(c, ali.id)
    assert (rows[1]["text"], rows[1]["actor"]) == ("Étape : Signé", "Sami")
    assert rows[0]["actor"] == ""


def test_links_use_the_current_network_address(monkeypatch):
    monkeypatch.setattr(config, "PUBLIC_BASE_URL", "")
    monkeypatch.setattr(network, "local_ip", lambda: "192.168.43.7")             # phone hotspot
    ali = new(conn())
    assert space_link(ali) == f"http://192.168.43.7:{network.app_port()}/Client?t={ali.token}"
    monkeypatch.setattr(network, "local_ip", lambda: None)                       # no network
    assert not network.reachable_from_phone(space_link(ali))
    monkeypatch.setattr(config, "PUBLIC_BASE_URL", "https://app.example.tn")     # real server
    assert space_link(ali).startswith("https://app.example.tn/Client?t=")
    assert network.app_port() == 8502                       # SOLARPILOT_PORT: the address of the old links


# ---------- settings ----------

def test_settings_roundtrip_and_new_fields():
    c = conn()
    assert repo.get_settings(c) == default_settings()
    s = default_settings()
    s.price_per_kwp_dt, s.advisor_name, s.ai_document_check = 3000, "Sami", True
    repo.save_settings(c, s)
    got = repo.get_settings(c)
    assert (got.price_per_kwp_dt, got.advisor_name, got.ai_document_check) == (3000, "Sami", True)
    # Settings saved by an older version still load: missing fields get their default,
    # removed fields (current_user, salespeople) are ignored.
    c.execute("UPDATE company SET settings_json=? WHERE id=1",
              ('{"company_name": "Ancien", "current_user": "Sami", "salespeople": ["Sami"]}',))
    old = repo.get_settings(c)
    assert old.company_name == "Ancien" and old.ai_document_check is False and old.panel_watt == 550


def test_slugify():
    assert repo.slugify("Soleil Sousse SARL") == "soleil-sousse-sarl"
    assert repo.slugify("Énergie & Co") == "energie-co"
    assert repo.slugify("!!!") == "installateur"


def test_the_website_address_follows_the_company_name():
    c = conn()
    s = default_settings()
    s.company_name = "Soleil Sousse SARL"
    repo.save_settings(c, s)
    s.company_name = "Énergie & Co"
    repo.save_settings(c, s)                                                 # renamed in Réglages
    assert repo.get_company_by_slug(c, "energie-co") == 1
    assert repo.get_company_by_slug(c, "soleil-sousse-sarl") is None


# ---------- old databases ----------

def test_database_from_the_first_version_is_upgraded(tmp_path):
    path = tmp_path / "old.db"
    old = sqlite3.connect(path)
    old.executescript("""
        CREATE TABLE company (id INTEGER PRIMARY KEY, name TEXT NOT NULL, logo TEXT, phone TEXT, settings_json TEXT);
        CREATE TABLE customer (id INTEGER PRIMARY KEY, name TEXT NOT NULL, phone TEXT, address TEXT,
            steg_ref TEXT, region TEXT, status TEXT NOT NULL DEFAULT 'offer_sent', lost_reason TEXT,
            last_contact_at TEXT, created_at TEXT NOT NULL DEFAULT (datetime('now')));
        CREATE TABLE offer (id INTEGER PRIMARY KEY, customer_id INTEGER, bill_json TEXT, usage_json TEXT,
            roof_json TEXT, kwp REAL, panels INTEGER, price REAL, subsidy REAL, savings REAL, payback REAL,
            pdf_path TEXT, created_at TEXT);
        CREATE TABLE document (id INTEGER PRIMARY KEY, customer_id INTEGER, type TEXT NOT NULL,
            file_path TEXT, check_status TEXT, check_notes TEXT);
        CREATE TABLE message (id INTEGER PRIMARY KEY, customer_id INTEGER, question TEXT,
            draft_answer TEXT, final_answer TEXT, approved INTEGER NOT NULL DEFAULT 0);
        INSERT INTO customer (name, status, last_contact_at) VALUES ('Ancien client', 'anme_file', '2026-11-20 10:00:00');
    """)
    old.commit()
    old.close()

    c = get_connection(path)
    customer = repo.list_customers(c)[0]
    assert customer.status == "submitted"
    assert len(customer.token) >= 16 and customer.company_id == 1
    assert customer.stage_since == datetime(2026, 11, 20, 10, 0)
    repo.add_note(c, customer.id, "ok")                       # new tables work
    assert repo.get_settings(c).company_name


# ---------- PDF and WhatsApp ----------

def test_pdf_and_offer_saved(tmp_path):
    c = conn()
    settings = default_settings()
    customer = new(c, "Client ÉÀ عربي")
    usage, offers = build_offers(bill(), settings)
    pdf = build_offer_pdf(customer, usage, offers, settings, out_dir=tmp_path)
    assert pdf.exists() and pdf.read_bytes()[:4] == b"%PDF"
    repo.save_offer(c, customer.id, bill(), usage, offers[-1], str(pdf))
    assert repo.latest_offer(c, customer.id)["panels"] == offers[-1].option.panels
    assert repo.latest_offer(c, customer.id)["company_id"] == 1


def test_whatsapp_messages():
    c = conn()
    settings = default_settings()
    _, offers = build_offers(bill(), settings)
    ali = new(c, "MR ALI BEN SALAH", status="signed")
    msg = offer_message(ali, offers[0], settings, published=True)
    assert msg.startswith("Bonjour Ali,") and "DT" in msg and space_link(ali) in msg
    assert ali.token not in offer_message(ali, offers[0], settings, published=False)   # no link to an empty space
    assert space_link(ali) in stage_message(ali) and "documents" in stage_message(ali)
    assert stage_message(new(c, "Sami", status="contact")) == ""
    assert wa_link("22 123 456", "a b").startswith("https://wa.me/21622123456?text=a%20b")
    assert wa_link("00216 22 123 456", "a").startswith("https://wa.me/21622123456?")
    assert wa_link("0033 6 12 34 56 78", "a").startswith("https://wa.me/33612345678?")   # another country


def test_formatting():
    assert format_dt(1312.4) == "1 312,400 DT"
    assert format_dt_round(3780.4) == "3 780 DT"
    assert first_name("MR KAMEL HADDAD") == "Kamel"
    assert first_name("Sonia") == "Sonia"


# ---------- website ----------

def test_website_contact_becomes_a_sorted_lead_without_duplicates():
    c = conn()
    answers = {"owner": "yes", "roof": "yes", "timing": "now"}
    lead = repo.create_lead(c, "Visiteur  Un", "98765432", answers, 3500, "Sousse")
    assert (lead.name, lead.status, lead.source, lead.temperature) == ("Visiteur Un", "contact", "Site web", "hot")
    assert lead.lead_answers["yearly_kwh"] == 3500
    again = repo.create_lead(c, "Visiteur Un", "98 765 432", {"owner": "no"}, None, "Sousse")
    assert again.id == lead.id and len(repo.list_customers(c)) == 1
    assert repo.timeline(c, lead.id)[0]["text"] == "Nouvelle demande sur le site web"
    assert repo.today_tasks(c)[0][1] == "Nouveau contact chaud : appeler"


def test_clean_phone():
    assert clean_phone("22 123 456") == clean_phone("+216 22 123 456") == clean_phone("0021622123456") == "22123456"
    assert clean_phone("123") == clean_phone("") == ""


def test_today_tasks_can_be_closed():
    c = conn()
    hot = new(c, "Chaud", status="contact", temperature="hot")
    called = new(c, "Appelé", status="contact")
    follow = new(c, "Relance")
    set_time(c, follow.id, "last_contact_at", 4)
    repo.set_next_action(c, hot.id, "Rappeler", date.today() + timedelta(days=2))   # a reminder replaces "appeler"
    repo.touch(c, called.id, "Client appelé")                                       # the "Appel fait" button
    repo.touch(c, follow.id)                                                        # the "Relance faite" button
    assert repo.today_tasks(c) == []
    repo.complete_next_action(c, hot.id)               # done: the contact does not come back as new
    assert repo.today_tasks(c) == []


def test_quick_photo_check_on_the_pc(tmp_path):
    from PIL import Image, ImageDraw, ImageFilter
    from solarpilot.files import is_360, photo_problem

    def jpeg(image):
        buffer = io.BytesIO()
        image.save(buffer, "JPEG")
        return buffer.getvalue()

    page = Image.new("RGB", (1200, 1600), "white")
    draw = ImageDraw.Draw(page)
    for y in range(80, 1500, 40):
        draw.text((60, y), "REPUBLIQUE TUNISIENNE  Carte d'identite nationale 0123456789 " * 2, fill="black")
    assert photo_problem(jpeg(page), "cin.jpg") is None
    assert photo_problem(jpeg(page.filter(ImageFilter.GaussianBlur(6))), "cin.jpg").startswith("Photo floue")
    assert photo_problem(jpeg(page.resize((300, 400))), "cin.jpg").startswith("Photo trop petite")
    assert photo_problem(b"%PDF-1.4 ...", "contrat.pdf") is None
    assert photo_problem(jpeg(page.filter(ImageFilter.GaussianBlur(6))), "toit.jpg", check_blur=False) is None
    assert is_360(jpeg(Image.new("RGB", (2000, 1000)))) and not is_360(jpeg(Image.new("RGB", (1000, 1000))))


def test_a_new_devis_is_private_until_published(tmp_path):
    c = conn()
    settings = default_settings()
    ali = new(c, "Ali Étude", status="contact")
    usage, offers = build_offers(bill(), settings)
    repo.set_next_action(c, ali.id, "Étude à préparer : facture reçue", date.today())
    offer_id = repo.save_offer(c, ali.id, bill(), usage, offers[-1], "")
    assert repo.latest_offer(c, ali.id) and repo.latest_offer(c, ali.id, published_only=True) is None
    repo.publish_offer(c, offer_id)
    assert repo.latest_offer(c, ali.id, published_only=True)["id"] == offer_id
    assert repo.get_customer(c, ali.id).next_action == ""
    with pytest.raises(KeyError):
        repo.publish_offer(c, offer_id, company_id=2)                        # never another company's devis


def test_the_same_person_is_found_by_phone_bill_or_name():
    c_db = conn()
    c = Customer(None, "Mme Doublon Test", "22 333 444", "", "123456789", "Sousse")
    repo.save_customer(c_db, c)
    assert repo.find_customer(c_db, phone="+216 22333444").id == c.id            # same phone
    assert repo.find_customer(c_db, steg_ref="123456789").id == c.id             # same bill
    assert repo.find_customer(c_db, name="  MME doublon   test ").id == c.id     # name, nothing else given
    assert repo.find_customer(c_db, phone="99000111", name="Mme Doublon Test") is None   # another phone: another person
    assert repo.create_lead(c_db, "Autre Nom", "", {}, None, "Sousse", steg_ref="123456789").id == c.id


def test_backup_copies_the_database_and_files_and_keeps_the_last_ones(tmp_path):
    from scripts.backup import backup, check
    store = tmp_path / "storage"
    (store / "uploads").mkdir(parents=True)
    (store / "uploads" / "cin.jpg").write_bytes(b"photo")
    (store / "llm_cache").mkdir()
    (store / "llm_cache" / "x.json").write_text("{}")
    (store / "demo").mkdir()
    (store / "demo" / "solarpilot.db").write_bytes(b"")          # another storage folder: not backed up here
    db = sqlite3.connect(store / "solarpilot.db")
    with db:
        db.execute("CREATE TABLE customer (id INTEGER PRIMARY KEY)")
        db.execute("INSERT INTO customer DEFAULT VALUES")
    db.close()
    for n in range(3):
        (tmp_path / "backups").mkdir(exist_ok=True)
        (tmp_path / "backups" / f"solarpilot-2026010{n}-000000.zip").write_bytes(b"old")
    last = backup(tmp_path / "backups", store, keep=2)
    names = zipfile.ZipFile(last).namelist()
    assert check(last) == 1 and "uploads/cin.jpg" in names
    assert not any(n.startswith(("llm_cache/", "demo/")) for n in names)
    assert sorted(f.name for f in (tmp_path / "backups").iterdir())[-1] == last.name
    assert len(list((tmp_path / "backups").glob("*.zip"))) == 2
