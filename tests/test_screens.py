"""Screens, run headless: CRM home, offer page, customer page, customer space, settings, login.

The screens share the test database (temporary folder, see conftest.py), so each test creates
its own customers and accounts with unique names. CRM screens are opened by a logged-in person.
"""
import time
from datetime import date

from PIL import Image
from streamlit.testing.v1 import AppTest

from solarpilot.config import DAILY_LIMITS
from solarpilot.db import repositories as repo
from solarpilot.models import BillData, Customer, DocumentCheck, Member
from solarpilot.ui.state import db

TIMEOUT = 30


def bill() -> BillData:
    return BillData.from_json({"is_steg_bill": True, "complete": True, "steg_ref": "123456789",
                               "period_start": "2022-08-09", "period_end": "2022-10-06",
                               "electricity_kwh": 400, "power_kva": 4, "amount_to_pay_dt": 92})


def customer(name: str, status: str = "contact", phone: str = "22123456") -> Customer:
    c = Customer(None, name, phone, "", "", "Sousse", status=status)
    repo.save_customer(db(), c)
    return c


def member(name: str, role: str = "sales", password: str = "motdepasse") -> Member:
    """The account `name` (created the first time)."""
    for m in repo.list_members(db()):
        if m.name == name:
            return m
    return repo.add_member(db(), name, role, password)


def owner() -> Member:
    return member("Test Responsable", "owner")


def crm(page: str, who: Member | None = None) -> AppTest:
    """A CRM screen opened by a logged-in team member (the responsable by default)."""
    who = who or owner()
    at = AppTest.from_file("app.py", default_timeout=TIMEOUT)    # the real entry: page links need it
    if page != "app.py":
        at.switch_page(page)
    at.session_state["member_id"] = who.id
    at.session_state["password_stamp"] = who.password_stamp
    at.session_state["login_at"] = time.time()
    return at


def space(c: Customer, code_typed: bool = True) -> AppTest:
    """The customer space of `c`, with the access code already typed (unless code_typed=False)."""
    at = AppTest.from_file("pages/Client.py", default_timeout=TIMEOUT)
    at.query_params["t"] = c.token
    if code_typed:
        at.session_state["space_open"] = c.id
    return at.run()


def click(at: AppTest, label: str) -> AppTest:
    return next(b for b in at.button if b.label == label).click().run()


def text_input(at: AppTest, label: str):
    return next(t for t in at.text_input if t.label == label)


def shows_customers(at: AppTest) -> bool:
    return any(t.value == "Aujourd'hui" for t in at.title)            # the login screen is titled "SolarPilot"


def test_all_screens_run():
    for page in ("app.py", "pages/Customer_list.py", "pages/Dashboard.py", "pages/Settings.py", "pages/Offer.py"):
        at = crm(page).run()
        assert not at.exception, page


def test_new_contact_opens_its_page():
    at = crm("app.py").run()
    click(at, "Nouveau client")
    text_input(at, "Nom").set_value("Contact Écran")
    text_input(at, "Note").set_value("Veut installer cet été")
    click(at, "Enregistrer")
    assert not at.exception
    assert at.title[0].value == "Contact Écran"                       # customer page opened
    saved = repo.list_customers(db(), search="Contact Écran")[0]
    assert saved.status == "contact" and saved.salesperson == "Test Responsable"
    assert any("Veut installer" in row["text"] for row in repo.timeline(db(), saved.id))


def test_home_lists_tasks():
    c = customer("Tâche Écran")
    at = crm("app.py").run()
    assert any(b.label == "Tâche Écran" for b in at.button)                 # the name opens the file
    assert any("appeler" in m.value for m in at.markdown)
    assert c.id


def test_manual_offer_for_an_existing_contact():
    contact = customer("Offre Écran")
    at = crm("pages/Offer.py")
    at.session_state["offer_customer_id"] = contact.id
    at.run()
    click(at, "Taper les chiffres")
    at.number_input[0].set_value(400)
    at.number_input[1].set_value(2)
    at.number_input[2].set_value(4)
    click(at, "OK")
    assert not at.exception
    assert len(at.metric) == 2                                         # savings + payback


def test_send_offer_moves_the_contact_forward():
    contact = customer("Envoi Écran")
    at = crm("pages/Offer.py")
    at.session_state["offer_customer_id"] = contact.id
    at.session_state["bill"] = bill()
    at.run()
    assert text_input(at, "Nom du client").value == "Envoi Écran"      # prefilled
    click(at, "Créer le devis")
    assert not at.exception
    got = repo.get_customer(db(), contact.id)
    assert got.status == "offer_sent"                                  # no duplicate customer
    assert repo.latest_offer(db(), contact.id) is not None
    assert len(repo.list_customers(db(), search="Envoi Écran")) == 1
    links = lambda: [b.proto.url for b in at.get("link_button")]
    assert links() and not any(got.token in u for u in links())      # not published: no link to an empty space
    click(at, "Publier dans l'espace client")
    assert not at.exception and any(got.token in u for u in links())   # published: the message carries the link


def test_customer_page_next_stage_and_reply():
    c = customer("Fiche Écran", status="offer_sent")
    repo.add_message(db(), c.id, "customer", "C'est garanti combien de temps ?", needs_installer=True)
    at = crm("pages/Customer.py")
    at.session_state["customer_id"] = c.id
    at.run()
    assert not at.exception and at.title[0].value == "Fiche Écran"
    click(at, "Passer à « Signé »")
    assert repo.get_customer(db(), c.id).status == "signed"
    at.text_area[0].set_value("Les panneaux sont garantis 25 ans.")
    click(at, "Répondre")
    assert not at.exception
    assert c.id not in [x.id for x in repo.customers_waiting_answer(db())]


def test_history_shows_who_did_it():
    sami = member("Sami Historique")
    c = customer("Historique Écran", status="offer_sent")
    at = crm("pages/Customer.py", sami)
    at.session_state["customer_id"] = c.id
    at.run()
    click(at, "Passer à « Signé »")
    row = repo.timeline(db(), c.id)[0]
    assert (row["text"], row["actor"]) == ("Étape : Signé", "Sami Historique")
    assert any(m.value.endswith("Étape : Signé · Sami Historique") for m in at.markdown)


def test_customer_space_shows_only_with_the_right_link():
    c = customer("MR KARIM ESPACE", status="signed")
    at = space(c)
    assert not at.exception
    assert any("Karim" in m.value for m in at.markdown)
    assert any("Il vous manque" in m.value for m in at.markdown)      # documents asked at "Signé"
    at.text_area[0].set_value("Quand vient le technicien ?")
    click(at, "Envoyer ma question")
    assert not at.exception
    assert c.id in [x.id for x in repo.customers_waiting_answer(db())]

    bad = AppTest.from_file("pages/Client.py", default_timeout=TIMEOUT)
    bad.query_params["t"] = c.token[:-1] + ("A" if c.token[-1] != "A" else "B")
    bad.run()
    assert bad.title[0].value == "Ce lien ne marche pas"
    assert not any("Karim" in m.value for m in bad.markdown)


def test_customer_space_never_shows_internal_notes():
    c = customer("Note Secrète", status="signed")
    repo.add_note(db(), c.id, "Client difficile, négocier dur")
    at = space(c)
    assert not any("négocier" in m.value for m in at.markdown)


def test_installer_validates_a_document_then_downloads_the_file(tmp_path):
    c = customer("Document Écran", status="signed")
    photo = tmp_path / "cin.jpg"
    Image.new("RGB", (40, 40), "white").save(photo)
    repo.save_document(db(), c.id, DocumentCheck("cin", "warning", "à vérifier"), str(photo), sent_by="customer")
    at = crm("pages/Customer.py")
    at.session_state["customer_id"] = c.id
    at.run()
    click(at, "Accepter")
    assert not at.exception
    assert repo.document_status(db(), c.id, ["cin"])["cin"] == "ok"
    click(at, "Préparer le dossier pour la STEG")
    assert not at.exception and at.session_state["zip"][0] == c.id
    assert repo.timeline(db(), c.id)[0]["text"] == "Dossier exporté en ZIP"
    assert any("Reçu et vérifié" in m.value for m in space(c).markdown)


def test_customer_space_daily_limit():
    c = customer("Limite Écran", status="signed")
    limit = DAILY_LIMITS["space_question"]
    for _ in range(limit):
        repo.use_quota(db(), f"space_question:{c.id}", limit)
    at = space(c)
    at.text_area[0].set_value("Encore une question")
    click(at, "Envoyer ma question")
    assert at.error and repo.list_messages(db(), c.id) == []


# ---------- accounts ----------

def test_each_person_logs_in_with_their_own_password():
    sami = member("Sami Connexion", password="sami2026")
    c = customer("MME LEILA PROTEGEE", status="signed")
    at = AppTest.from_file("app.py", default_timeout=TIMEOUT).run()         # nobody logged in
    assert not shows_customers(at)
    at.selectbox[0].set_value(sami.id)
    text_input(at, "Mot de passe").set_value("mauvais")
    click(at, "Se connecter")
    assert at.error and not shows_customers(at)
    text_input(at, "Mot de passe").set_value("sami2026")
    click(at, "Se connecter")
    assert shows_customers(at) and any("Sami Connexion" in m.value for m in at.sidebar.markdown)
    for page in ("pages/Customer.py", "pages/Customer_list.py", "pages/Dashboard.py", "pages/Offer.py",
                 "pages/Settings.py"):
        other = AppTest.from_file(page, default_timeout=TIMEOUT).run()      # new session
        assert any(t.label == "Mot de passe" for t in other.text_input), page
    at = space(c, code_typed=False)                                          # customer: a code, no password
    assert not any(t.label == "Mot de passe" for t in at.text_input)
    assert any(t.label == "Code d'accès" for t in at.text_input)


def test_too_many_wrong_passwords_lock_the_account_for_the_day():
    sami = member("Sami Bloqué", password="sami2026")
    at = AppTest.from_file("app.py", default_timeout=TIMEOUT).run()
    at.selectbox[0].set_value(sami.id)
    text_input(at, "Mot de passe").set_value("mauvais")
    click(at, "Se connecter")
    assert repo.quota_used(db(), f"login_fail:{sami.id}") == 1                 # a wrong password counts
    for _ in range(DAILY_LIMITS["login_fail"] - 1):
        repo.use_quota(db(), f"login_fail:{sami.id}", DAILY_LIMITS["login_fail"])
    text_input(at, "Mot de passe").set_value("sami2026")                    # even the right one waits
    click(at, "Se connecter")
    assert not shows_customers(at) and any("Trop d'essais" in e.value for e in at.error)


def test_salesperson_cannot_change_the_settings():
    sami = member("Sami Réglages")
    at = crm("pages/Settings.py", sami).run()
    assert at.title[0].value == "Mon compte" and not at.tabs                 # own account only
    assert any(b.label == "Changer mon mot de passe" for b in at.button)
    boss = crm("pages/Settings.py").run()
    assert boss.title[0].value == "Réglages"
    assert [t.label for t in boss.tabs] == ["Entreprise", "Site", "Équipe", "Compte"]


def test_responsable_adds_a_person_and_deactivates_them():
    at = crm("pages/Settings.py").run()
    text_input(at, "Nom").set_value("Amine Équipe")
    text_input(at, "Mot de passe provisoire (6 caractères minimum)").set_value("amine2026")
    click(at, "Ajouter")
    assert not at.exception
    amine = member("Amine Équipe")
    assert repo.login(db(), amine.id, "amine2026") is not None

    session = crm("app.py", amine).run()                                    # Amine works...
    assert shows_customers(session)
    repo.set_member_active(db(), amine.id, False)                           # ...then is deactivated
    session.run()
    assert not shows_customers(session)
    assert any("désactivé" in i.value for i in session.info)


def test_session_ends_after_12_hours():
    at = crm("app.py")
    at.session_state["login_at"] = time.time() - 13 * 3600
    at.run()
    assert not shows_customers(at) and any("12 heures" in i.value for i in at.info)


def test_first_use_creates_the_responsable_account():
    conn = db()                     # one connection: outside a running app each db() call opens a new one
    saved = conn.execute("SELECT * FROM team_member").fetchall()
    conn.execute("DELETE FROM team_member")
    conn.commit()
    try:
        at = AppTest.from_file("app.py", default_timeout=TIMEOUT).run()
        assert not shows_customers(at)
        text_input(at, "Votre nom").set_value("Nadia Première")
        text_input(at, "Mot de passe (6 caractères minimum)").set_value("soleil2026")
        text_input(at, "Le même mot de passe").set_value("soleil2026")
        click(at, "Créer le compte")
        assert not at.exception and shows_customers(at)
        assert [(m.name, m.role) for m in repo.list_members(conn)] == [("Nadia Première", "owner")]
    finally:
        conn.execute("DELETE FROM team_member")
        conn.executemany("INSERT INTO team_member VALUES (?, ?, ?, ?, ?, ?, ?)", [tuple(r) for r in saved])
        conn.commit()


def test_installer_can_overrule_the_ai_check(tmp_path):
    c = customer("Refus IA Écran", status="signed")
    photo = tmp_path / "cin.jpg"
    Image.new("RGB", (40, 40), "white").save(photo)
    repo.save_document(db(), c.id, DocumentCheck("cin", "rejected", "Vérification IA : document illisible"),
                       str(photo), sent_by="customer")
    at = crm("pages/Customer.py")
    at.session_state["customer_id"] = c.id
    at.run()
    assert any("Refusé automatiquement (IA)" in m.value for m in at.markdown)
    click(at, "Accepter quand même")
    assert repo.document_status(db(), c.id, ["cin"])["cin"] == "ok"


def test_customer_space_assistant_answers_a_known_question():
    c = customer("Assistant Espace", status="signed")
    at = space(c)
    at.text_area[0].set_value("Comment faire légaliser ma signature ?")
    click(at, "Envoyer ma question")
    assert not at.exception
    messages = repo.list_messages(db(), c.id)
    assert [m["sender"] for m in messages] == ["customer", "agent"]
    assert "municipalité" in messages[1]["body"] and not messages[0]["needs_installer"]


def test_customer_space_asks_the_code_and_locks_after_5_wrong_tries():
    c = customer("MME CODE SECRET", status="signed", phone="22 345 678")
    at = space(c, code_typed=False)
    assert not any("Code" in m.value and "Secret" in m.value for m in at.markdown)   # no name before the code
    assert not any("Il vous manque" in m.value for m in at.markdown)
    text_input(at, "Code d'accès").set_value("1111")
    click(at, "Ouvrir mon espace")
    assert at.error and "Encore 4 essais" in at.error[0].value
    text_input(at, "Code d'accès").set_value("5678")
    click(at, "Ouvrir mon espace")
    assert any("Bonjour <b>Code</b>" in m.value for m in at.markdown)

    for _ in range(DAILY_LIMITS["space_code"]):
        repo.use_quota(db(), f"space_code:{c.id}", DAILY_LIMITS["space_code"])
    locked = space(c, code_typed=False)
    assert "Trop d'essais" in locked.error[0].value and not locked.text_input


def test_customer_without_phone_opens_with_the_link_only():
    c = customer("Sans Téléphone Espace", status="signed", phone="")
    at = space(c, code_typed=False)
    assert any("Il vous manque" in m.value for m in at.markdown)


def test_other_questions_go_to_the_advisor_without_automatic_answer():
    c = customer("Question Conseiller", status="signed")
    at = space(c)
    at.text_area[0].set_value("Est-ce que ça marche sur une terrasse en béton ?")
    click(at, "Envoyer ma question")
    messages = repo.list_messages(db(), c.id)
    assert [m["sender"] for m in messages] == ["customer"] and messages[0]["needs_installer"]
    assert "vous répond bientôt" in at.success[0].value


def with_offer(c: Customer, tmp_path) -> None:
    from solarpilot.core.offer import build_offers
    from solarpilot.output.offer_pdf import build_offer_pdf
    from solarpilot.reference import default_settings
    usage, offers = build_offers(bill(), default_settings())
    pdf = build_offer_pdf(c, usage, offers, default_settings(), out_dir=tmp_path)
    repo.save_offer(db(), c.id, bill(), usage, offers[-1], str(pdf), published=True)


def test_customer_accepts_the_devis_and_the_installer_gets_the_task(tmp_path):
    c = customer("Client Accepte", status="offer_sent")
    with_offer(c, tmp_path)
    at = space(c)
    at.button(key="accept_devis").click().run()
    assert not at.exception
    saved = repo.get_customer(db(), c.id)
    assert saved.status == "signed" and saved.next_action == "Devis accepté : préparer le contrat"
    assert (c.id, "Devis accepté : préparer le contrat") in [(x.id, r) for x, r in repo.today_tasks(db())]
    assert any(a["text"] == "Devis accepté par le client dans son espace" for a in repo.timeline(db(), c.id))
    assert any("Il vous manque" in m.value for m in at.markdown)            # now the papers to send
    assert not any(b.key == "accept_devis" for b in at.button)


def test_after_installation_savings_and_a_neighbour_recommended(tmp_path):
    c = customer("Client Installé", status="installed")
    with_offer(c, tmp_path)
    at = space(c)
    at.number_input[0].set_value(18.0)
    click(at, "Enregistrer ma facture")
    assert not at.exception and repo.bill_after(db(), c.id) == 18.0
    assert any("92 DT" in m.value and "74 DT de moins" in m.value for m in at.markdown)

    text_input(at, "Nom du voisin").set_value("Voisin Recommandé")
    text_input(at, "Son téléphone").set_value("98 765 432")
    click(at, "Envoyer")
    assert at.error and not repo.find_customer(db(), phone="98765432")       # the neighbour must agree
    at.checkbox[0].check()
    click(at, "Envoyer")
    lead = repo.find_customer(db(), phone="98765432")
    assert lead.source == "Recommandation" and lead.status == "contact"
    assert repo.timeline(db(), lead.id)[0]["text"] == "Recommandé par Client Installé"


def test_contact_space_asks_bill_and_roof_then_shows_the_study_once_published(tmp_path):
    c = customer("Contact Étude", status="contact")
    at = space(c)
    assert any(b.label == "Envoyer ma facture" for b in at.button)
    assert any(b.label == "Envoyer la photo" for b in at.button)

    photo = tmp_path / "facture.jpg"
    Image.new("RGB", (800, 1000), "white").save(photo)
    repo.save_document(db(), c.id, DocumentCheck("steg_bill", "warning", "envoyée"), str(photo), sent_by="customer")
    pano = tmp_path / "toit360.jpg"
    Image.new("RGB", (2000, 1000), "skyblue").save(pano)
    repo.save_document(db(), c.id, DocumentCheck("roof_360", "ok", "envoyée"), str(pano), sent_by="customer")
    c.lead_answers = {"estimate": [40, 50]}
    repo.save_customer(db(), c)
    at = space(c)
    assert not at.exception
    assert any("Facture reçue. Estimation : entre 40 et 50 DT" in m.value and "en préparation" in m.value
               for m in at.markdown)

    with_offer(c, tmp_path)
    offer = repo.latest_offer(db(), c.id)
    write = db()
    write.execute("UPDATE offer SET published=0 WHERE id=?", (offer["id"],))
    write.commit()
    assert not any("Mon étude" in m.value for m in space(c).markdown)       # not before the installer publishes
    repo.set_next_action(db(), c.id, "Étude à préparer : facture reçue", date.today())
    fiche = crm("pages/Customer.py")
    fiche.session_state["customer_id"] = c.id
    fiche.run()
    assert not fiche.exception and any("Toit du client" in m.value for m in fiche.markdown)
    fiche.button(key=f"publish_{offer['id']}").click().run()
    assert not fiche.exception and repo.latest_offer(db(), c.id, published_only=True)
    assert repo.get_customer(db(), c.id).next_action == ""                   # "Étude à préparer" closed
    texts = " ".join(m.value for m in space(c).markdown)
    assert "Mon étude" in texts and "Facture avant" in texts and "Facture après" in texts and "subvention PROSOL" in texts


def test_a_devis_not_published_yet_is_never_announced_in_the_space(tmp_path):
    c = customer("Client Attente", status="offer_sent")
    with_offer(c, tmp_path)
    offer = repo.latest_offer(db(), c.id)
    write = db()
    write.execute("UPDATE offer SET published=0 WHERE id=?", (offer["id"],))
    write.commit()
    texts = " ".join(m.value for m in space(c).markdown)
    assert "Étude en préparation" in texts and "Votre devis est prêt" not in texts and "Mon étude" not in texts
    repo.publish_offer(db(), offer["id"])
    texts = " ".join(m.value for m in space(c).markdown)
    assert "Votre devis est prêt" in texts and "Mon étude" in texts and "Étude en préparation" not in texts


def test_problem_reported_after_installation_reaches_the_crm_and_is_solved():
    c = customer("Client Problème", status="installed")
    at = space(c)
    at.selectbox[0].set_value("Onduleur")
    next(t for t in at.text_area if t.label == "Décrivez le problème").set_value("Voyant rouge depuis hier")
    click(at, "Signaler le problème")
    assert not at.exception and "vous contacte" in at.success[0].value
    assert (c.id, "Problème signalé : Onduleur") in [(x.id, r) for x, r in repo.today_tasks(db())]
    fiche = crm("pages/Customer.py")
    fiche.session_state["customer_id"] = c.id
    fiche.run()
    problem = repo.list_problems(db(), c.id)[0]
    fiche.button(key=f"solve_{problem['id']}").click().run()
    assert not fiche.exception and repo.list_problems(db(), c.id)[0]["solved_at"]
    assert c.id not in [x.id for x, _ in repo.today_tasks(db())]
    assert any("Réglé" in m.value for m in space(c).markdown)


def test_client_list_keeps_its_search_after_opening_a_client():
    c = customer("Filtre Écran")
    at = crm("pages/Customer_list.py").run()
    at.text_input[0].set_value("Filtre Écran").run()
    assert any("Filtre Écran" in m.value for m in at.markdown)
    at.session_state["customer_id"] = c.id
    at.switch_page("pages/Customer.py").run()
    assert not at.exception and at.title[0].value == "Filtre Écran"
    at.switch_page("pages/Customer_list.py").run()
    assert not at.exception and at.text_input[0].value == "Filtre Écran"


def test_review_from_the_space_waits_for_the_installer_then_is_published():
    c = customer("Client Avis", status="installed")
    at = space(c)
    next(r for r in at.radio if r.label == "Votre note").set_value(4)
    next(t for t in at.text_area if t.label == "En quelques mots (facultatif)").set_value("Équipe sérieuse")
    click(at, "Envoyer mon avis")
    assert not at.exception and repo.get_review(db(), c.id)["status"] == "new"
    assert (c.id, "Avis client à publier") in [(x.id, r) for x, r in repo.today_tasks(db())]
    fiche = crm("pages/Customer.py")
    fiche.session_state["customer_id"] = c.id
    fiche.run()
    review = repo.get_review(db(), c.id)
    fiche.button(key=f"review_show_{review['id']}").click().run()
    assert not fiche.exception and repo.get_review(db(), c.id)["status"] == "shown"
    assert "Équipe sérieuse" in [r["text"] for r in repo.public_reviews(db())]
    assert any("Publié sur le site" in m.value for m in space(c).markdown)
