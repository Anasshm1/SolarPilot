"""The API behind the screens: login rules, JSON or file forms only, settings and team, the devis,
files sent by the installer and the customer, the customer space and its code."""
import io
import os
import tempfile
from urllib.parse import unquote

# an empty database, whatever is imported first: never the real one, never the demo
os.environ["SOLARPILOT_STORAGE"] = tempfile.mkdtemp()
os.environ["PUBLIC_BASE_URL"] = "http://test"

from fastapi.testclient import TestClient  # noqa: E402
from PIL import Image  # noqa: E402

from solarpilot.db import repositories as repo  # noqa: E402
from solarpilot.db.connection import connect  # noqa: E402
from solarpilot.errors import UnreadableImageError  # noqa: E402
from solarpilot.models import BillData  # noqa: E402
from solarpilot import api as main  # noqa: E402
from solarpilot.api import app  # noqa: E402

FILES = {"X-SolarPilot": "1"}
team = TestClient(app)
team.post("/api/first-account", json={"name": "Sami", "password": "soleil2026", "again": "soleil2026"})


def photo(width: int = 600, height: int = 600, sharp: bool = True) -> bytes:
    """A PNG the upload checks accept (noise has sharp edges) or refuse as blurry (one flat color)."""
    image = Image.effect_noise((width, height), 90) if sharp else Image.new("L", (width, height), 200)
    out = io.BytesIO()
    image.convert("RGB").save(out, "PNG")
    return out.getvalue()


def fields(**values) -> dict:
    """Form fields sent as a file form (multipart), as the screens send them."""
    return {k: (None, str(v)) for k, v in values.items()}


def new_customer(name: str, phone: str = "", status: str = "contact") -> int:
    cid = team.post("/api/customers", json={"name": name, "phone": phone, "source": "Facebook"}).json()["id"]
    if status != "contact":
        with connect() as conn:
            repo.update_status(conn, cid, status)
    return cid


def open_space(cid: int) -> tuple[TestClient, str]:
    """The customer's browser, already past the code."""
    file = team.get(f"/api/customers/{cid}").json()
    token, visitor = file["space"]["link"].split("t=")[1], TestClient(app)
    if file["space"]["code"]:
        assert visitor.post(f"/api/space/{token}/code", json={"code": file["space"]["code"]}).status_code == 200
    return visitor, f"/api/space/{token}"


def typed_offer(cid: int | None, name: str, phone: str = "") -> dict:
    """A devis from typed bill values, the recommended size, like the installer on the Devis screen."""
    empty = team.get("/api/offer/start").json()["empty"]["bill"]
    view = team.post("/api/offer/preview", json={"bill": empty, "edit": {"kwh": 700, "months": 2, "kva": 6,
                                                                          "end": "2026-10-31"}}).json()
    return team.post("/api/offers", json={"bill": view["bill"], "choice": len(view["options"]) - 1, "name": name,
                                          "phone": phone, "customer_id": cid}).json()


# ---------- login and sessions ----------

def test_first_account_opens_a_session_and_only_once():
    assert team.get("/api/session").json()["member"]["name"] == "Sami"
    again = TestClient(app).post("/api/first-account", json={"name": "Autre", "password": "x" * 8, "again": "x" * 8})
    assert again.status_code == 400


def test_no_session_no_data_and_wrong_password_refused():
    stranger = TestClient(app)
    assert stranger.get("/api/today").status_code == 401
    member_id = stranger.get("/api/session").json()["accounts"][0]["id"]
    assert stranger.post("/api/login", json={"member_id": member_id, "password": "faux"}).status_code == 401
    assert stranger.post("/api/login", json={"member_id": member_id, "password": "soleil2026"}).status_code == 200
    assert stranger.get("/api/today").status_code == 200


def test_writes_must_be_json_or_a_file_form_with_the_header():
    assert team.post("/api/login", data={"member_id": 1, "password": "x"}).status_code == 415
    cid = new_customer("Client Formulaire")
    sent = {"files": {"file": ("cin.png", photo(), "image/png")}, "data": {"doc_type": "cin"}}
    assert team.post(f"/api/customers/{cid}/documents", **sent).status_code == 415          # another website
    assert team.post(f"/api/customers/{cid}/documents", headers=FILES, **sent).status_code == 200


def test_too_many_wrong_passwords_lock_the_account_for_the_day(monkeypatch):
    monkeypatch.setattr(main.time, "sleep", lambda _: None)
    team.post("/api/team", json={"name": "Nour", "role": "sales", "password": "nour2026"})
    nour = next(m.id for m in repo.list_members(connect()) if m.name == "Nour")
    guess = TestClient(app)
    for _ in range(20):
        assert guess.post("/api/login", json={"member_id": nour, "password": "faux"}).status_code == 401
    assert guess.post("/api/login", json={"member_id": nour, "password": "nour2026"}).status_code == 429


def test_session_ends_after_12_hours():
    late = TestClient(app)
    member_id = late.get("/api/session").json()["accounts"][0]["id"]
    late.post("/api/login", json={"member_id": member_id, "password": "soleil2026"})
    main._sessions[late.cookies["sp_team"]]["at"] -= 13 * 3600
    answer = late.get("/api/today")
    assert answer.status_code == 401 and "12 heures" in answer.json()["detail"]


# ---------- settings and team ----------

def test_salesperson_sees_only_their_account_and_cannot_change_settings():
    team.post("/api/team", json={"name": "Yassine", "role": "sales", "password": "yassine1"})
    yassine = TestClient(app)
    yid = next(m.id for m in repo.list_members(connect()) if m.name == "Yassine")
    yassine.post("/api/login", json={"member_id": yid, "password": "yassine1"})
    assert set(yassine.get("/api/settings").json()) == {"me"}
    assert yassine.post("/api/team", json={"name": "X", "role": "owner", "password": "xxxxxx"}).status_code == 403
    assert yassine.post("/api/settings/purge", json={}).status_code == 403


def test_responsable_deactivates_a_person_and_their_session_closes():
    team.post("/api/team", json={"name": "Hela", "role": "sales", "password": "hela2026"})
    hid = next(m.id for m in repo.list_members(connect()) if m.name == "Hela")
    hela = TestClient(app)
    hela.post("/api/login", json={"member_id": hid, "password": "hela2026"})
    assert hela.get("/api/today").status_code == 200
    assert team.post(f"/api/team/{hid}/active", json={"active": False}).status_code == 200
    assert "désactivé" in hela.get("/api/today").json()["detail"]
    me = team.get("/api/session").json()["member"]["id"]
    assert team.post(f"/api/team/{me}/active", json={"active": False}).status_code == 400      # not oneself


def test_new_password_closes_the_other_sessions_only(monkeypatch):
    monkeypatch.setattr(main.time, "sleep", lambda _: None)
    team.post("/api/team", json={"name": "Rim", "role": "owner", "password": "rim20261"})
    rid = next(m.id for m in repo.list_members(connect()) if m.name == "Rim")
    phone, laptop = TestClient(app), TestClient(app)
    for browser in (phone, laptop):
        browser.post("/api/login", json={"member_id": rid, "password": "rim20261"})
    assert laptop.post("/api/account/password", json={"current": "faux", "new": "rim20262"}).status_code == 400
    assert laptop.post("/api/account/password", json={"current": "rim20261", "new": "rim20262"}).status_code == 200
    assert laptop.get("/api/today").status_code == 200
    assert phone.get("/api/today").status_code == 401


def test_company_and_website_settings_with_logo_and_photos():
    s = team.get("/api/settings").json()
    form = {**{k: str(v) for k, v in s["company"].items() if k != "ai_document_check"}, "company_name": "Soleil Test"}
    assert team.post("/api/settings/company", data=form, headers=FILES,
                     files={"logo": ("logo.png", photo(200, 200), "image/png")}).status_code == 200
    s = team.get("/api/settings").json()
    assert s["company"]["company_name"] == "Soleil Test" and s["logo"]
    assert team.get(s["logo"]).headers["content-type"] == "image/png"
    site = {"site_color": "#F97316", "site_color2": "#1F2937", "site_years": "5", "site_tagline": "Bonjour"}
    bad = team.post("/api/settings/site", data=site, headers=FILES, files=[("photos", ("a.png", b"pas une image", "image/png"))])
    assert bad.status_code == 400 and "Rien n'a été enregistré" in bad.json()["detail"]
    photos = [("photos", (f"p{i}.png", photo(300, 200), "image/png")) for i in range(2)]
    assert team.post("/api/settings/site", data=site, headers=FILES, files=photos).status_code == 200
    assert team.get("/api/settings").json()["site"]["photos"] == 2
    wrong_color = team.post("/api/settings/site", files=fields(**{**site, "site_color": "red"}), headers=FILES)
    assert wrong_color.status_code == 422


# ---------- customers and devis ----------

def test_customer_file_and_stages():
    cid = new_customer("Client Test", "22 123 456")
    file = team.get(f"/api/customers/{cid}").json()
    assert file["stage"]["key"] == "contact" and file["space"]["code"] == "3456"
    assert team.post(f"/api/customers/{cid}/stage", json={"action": "next"}).status_code == 400   # needs a devis
    assert team.post(f"/api/customers/{cid}/stage", json={"action": "lost", "reason": "Trop cher"}).status_code == 200
    rows = team.get("/api/customers", params={"stage": "lost"}).json()["rows"]
    assert [r["name"] for r in rows] == ["Client Test"]
    assert team.get(f"/api/customers/{cid}").json()["timeline"][0]["actor"] == "Sami"     # who did it


def test_devis_from_typed_values_moves_the_contact_forward_without_duplicate():
    cid = new_customer("Karim Devis", "22 555 111")
    saved = typed_offer(cid, "Karim Devis", "22 555 111")
    assert saved["customer_id"] == cid and not saved["merged"]
    assert "Client?t=" in unquote(saved["whatsapp"]["published"]) and "Client?t=" not in unquote(saved["whatsapp"]["draft"])
    file = team.get(f"/api/customers/{cid}").json()
    assert file["stage"]["key"] == "offer_sent" and file["offer"]["has_pdf"]
    assert team.get(f"/api/customers/{cid}/offer.pdf").content[:5] == b"%PDF-"
    again = typed_offer(None, "Karim D.", "22555111")              # same phone typed again: same file
    assert again["customer_id"] == cid and again["merged"]


def test_devis_needs_the_consumption():
    empty = team.get("/api/offer/start").json()["empty"]["bill"]
    no_kwh = team.post("/api/offer/preview", json={"bill": empty, "edit": {"kwh": 0, "months": 2, "end": "2026-10-31"}})
    assert no_kwh.status_code == 400 and "kWh" in no_kwh.json()["detail"]
    assert team.post("/api/offers", json={"bill": empty, "choice": 0, "name": "X"}).status_code == 400


def test_bill_photo_is_read_and_unreadable_photo_refused(monkeypatch):
    read = BillData.from_json({"is_steg_bill": True, "electricity_kwh": 640, "period_start": "2026-08-01",
                               "period_end": "2026-09-30", "power_kva": 4, "uncertain_fields": ["electricity_kwh"]})
    monkeypatch.setattr(main, "read_bill", lambda data: read)
    view = team.post("/api/offer/read", headers=FILES, files={"photo": ("f.jpg", photo(), "image/png")}).json()
    assert view["check"] and view["line"].startswith("640 kWh") and view["options"]

    def unreadable(data):
        raise UnreadableImageError("not a bill")
    monkeypatch.setattr(main, "read_bill", unreadable)
    refused = team.post("/api/offer/read", headers=FILES, files={"photo": ("f.jpg", photo(), "image/png")})
    assert refused.status_code == 400 and "STEG" in refused.json()["detail"]


def test_installer_adds_a_document_and_it_counts_as_validated():
    cid = new_customer("Lina Dossier", status="signed")
    wrong = team.post(f"/api/customers/{cid}/documents", headers=FILES, data={"doc_type": "cin"},
                      files={"file": ("cin.txt", b"hello", "text/plain")})
    assert wrong.status_code == 400
    assert team.post(f"/api/customers/{cid}/documents", headers=FILES, data={"doc_type": "cin"},
                     files={"file": ("cin.pdf", b"%PDF-1.4 test", "application/pdf")}).status_code == 200
    assert team.get(f"/api/customers/{cid}").json()["documents"]["valid"] == 1
    assert team.get(f"/api/customers/{cid}/dossier.zip").headers["content-type"] == "application/zip"


# ---------- customer space ----------

def test_space_needs_the_code_and_counts_wrong_ones():
    cid = new_customer("Amel Ben Salah", "98 765 432")
    token = team.get(f"/api/customers/{cid}").json()["space"]["link"].split("t=")[1]
    visitor = TestClient(app)
    assert visitor.get(f"/api/space/{token}").json()["locked"] is True
    assert visitor.post(f"/api/space/{token}/question", json={"text": "Bonjour"}).status_code == 401
    wrong = visitor.post(f"/api/space/{token}/code", json={"code": "0000"})
    assert wrong.status_code == 400 and "Encore 4 essais" in wrong.json()["detail"]
    assert visitor.post(f"/api/space/{token}/code", json={"code": "5432"}).status_code == 200
    page = visitor.get(f"/api/space/{token}").json()
    assert page["locked"] is False and page["step"]["label"] == "Contact" and "notes" not in page


def test_unknown_space_link():
    assert TestClient(app).get("/api/space/pas-un-vrai-lien").status_code == 404


def test_space_bill_gives_an_estimate_and_a_task_and_refuses_bad_photos():
    cid = new_customer("Sonia Facture", "22 111 222")
    visitor, base = open_space(cid)
    blurry = visitor.post(f"{base}/bill", headers=FILES, data={"amount": "92", "months": "2"},
                          files={"photo": ("f.png", photo(sharp=False), "image/png")})
    assert blurry.status_code == 400 and "floue" in blurry.json()["detail"]
    sent = visitor.post(f"{base}/bill", headers=FILES, data={"amount": "92", "months": "2"},
                        files={"photo": ("f.png", photo(), "image/png")})
    assert sent.status_code == 200 and "Estimation" in sent.json()["notice"]
    assert visitor.get(base).json()["study_files"]["bill"].startswith("Facture reçue")
    file = team.get(f"/api/customers/{cid}").json()
    assert file["next_action"]["text"] == "Étude à préparer : facture reçue"
    assert team.get("/api/offer/start", params={"customer": cid}).json()["sent_bill"]


def test_space_roof_360_photo_is_checked_and_shown():
    cid = new_customer("Walid Toit", "22 333 444")
    visitor, base = open_space(cid)
    square = visitor.post(f"{base}/roof", headers=FILES, data={"kind": "roof_360"},
                          files={"photo": ("r.png", photo(), "image/png")})
    assert square.status_code == 400 and "360" in square.json()["detail"]
    assert visitor.post(f"{base}/roof", headers=FILES, data={"kind": "roof_360"},
                        files={"photo": ("r.png", photo(1000, 500), "image/png")}).status_code == 200
    assert visitor.get(base).json()["study_files"]["roof_360"] is True
    assert visitor.get(f"{base}/roof360").headers["content-type"] == "image/jpeg"
    roof = team.get(f"/api/customers/{cid}").json()["documents"]["roof"]
    assert roof[0]["pano"] and team.get(f"/api/customers/{cid}/documents/{roof[0]['id']}/pano").status_code == 200


def test_space_paper_waits_for_the_installer_then_is_validated():
    cid = new_customer("Hedi Papiers", "22 777 888", status="signed")
    visitor, base = open_space(cid)
    page = visitor.get(base).json()
    assert page["papers"]["choices"][0]["key"] == "cin"
    assert visitor.post(f"{base}/paper", headers=FILES, data={"doc_type": "cin"},
                        files={"file": ("cin.png", photo(), "image/png")}).status_code == 200
    review = team.get(f"/api/customers/{cid}").json()["documents"]["to_review"]
    assert [d["label"] for d in review] == ["Copie de la CIN"]
    team.post(f"/api/customers/{cid}/documents/{review[0]['id']}/review", json={"ok": True})
    assert visitor.get(base).json()["papers"]["rows"][0]["chip"]["kind"] == "ok"


def test_space_daily_upload_limit():
    cid = new_customer("Mouna Limite", "22 999 000")
    visitor, base = open_space(cid)
    roof = {"headers": FILES, "data": {"kind": "roof_front"}}
    answers = [visitor.post(f"{base}/roof", files={"photo": ("r.png", photo(400, 400), "image/png")}, **roof).status_code
               for _ in range(21)]
    assert answers[:20] == [200] * 20 and answers[20] == 429


def test_devis_reaches_the_space_only_once_published_and_can_be_accepted():
    cid = new_customer("Nabil Etude", "22 444 555")
    typed_offer(cid, "Nabil Etude", "22 444 555")
    visitor, base = open_space(cid)
    page = visitor.get(base).json()
    assert "study" not in page and page["step"]["label"] == "Étude en préparation"
    team.post(f"/api/customers/{cid}/publish", json={})
    assert visitor.get(base).json()["study"]["can_accept"]
    assert visitor.post(f"{base}/accept", json={}).status_code == 200
    file = team.get(f"/api/customers/{cid}").json()
    assert file["stage"]["key"] == "signed" and file["next_action"]["text"].startswith("Devis accepté")


def test_after_installation_bill_problem_with_photo_review_and_neighbour():
    cid = new_customer("Hela Installee", "22 666 777")
    typed_offer(cid, "Hela Installee", "22 666 777")
    with connect() as conn:
        repo.update_status(conn, cid, "installed")
    visitor, base = open_space(cid)
    assert visitor.post(f"{base}/bill-after", headers=FILES, files=fields(amount="")).status_code == 400
    assert visitor.post(f"{base}/bill-after", headers=FILES, files=fields(amount="18")).status_code == 200
    assert visitor.get(base).json()["after"]["savings"][-1]["value"] == "18 DT"
    assert visitor.post(f"{base}/problem", headers=FILES, data={"kind": "Onduleur", "text": "Voyant rouge"},
                        files={"photo": ("p.png", photo(), "image/png")}).status_code == 200
    problem = team.get(f"/api/customers/{cid}").json()["problems"][0]
    assert problem["photo"] == "image"
    assert team.get(f"/api/customers/{cid}/problems/{problem['id']}/photo").status_code == 200
    team.post(f"/api/customers/{cid}/problems/{problem['id']}/solve", json={})
    assert team.get(f"/api/customers/{cid}").json()["problems"] == []
    assert visitor.post(f"{base}/review", json={"stars": 5, "text": "Très bien"}).status_code == 200
    neighbour = visitor.post(f"{base}/referral", json={"name": "Voisin", "phone": "22 000 111", "agreed": True})
    assert neighbour.status_code == 200
    assert team.get("/api/customers", params={"search": "Voisin"}).json()["rows"]


# ---------- what the screens show (moved from the Streamlit screen tests) ----------

def test_main_button_follows_the_step_and_tells_the_new_step():
    contact = team.get(f"/api/customers/{new_customer('Contact Étape')}").json()
    assert contact["stage"]["next"] is None and contact["done"]["label"] == "Appel fait"     # "Faire un devis"
    signed = new_customer("Signé Étape", status="signed")
    assert team.get(f"/api/customers/{signed}").json()["stage"]["next"] == "Dossier complet"
    assert team.post(f"/api/customers/{signed}/stage", json={"action": "next"}).json()["label"] == "Dossier complet"


def test_done_from_today_plans_the_next_reminder_in_the_calendar():
    cid = new_customer("Contact Rappel", "22 111 333")
    assert cid in [t["id"] for t in team.get("/api/today").json()["tasks"]]
    team.post(f"/api/customers/{cid}/done", json={"kind": "call", "days": 1})
    today = team.get("/api/today").json()
    assert cid not in [t["id"] for t in today["tasks"]]
    assert any("Contact Rappel" in day["names"] for day in today["calendar"])


def test_dashboard_team_table_for_the_responsable_only():
    team.post("/api/team", json={"name": "Vendeur Tableau", "role": "sales", "password": "vendeur1"})
    vid = next(m.id for m in repo.list_members(connect()) if m.name == "Vendeur Tableau")
    seller = TestClient(app)
    seller.post("/api/login", json={"member_id": vid, "password": "vendeur1"})
    boss_view, seller_view = team.get("/api/dashboard").json(), seller.get("/api/dashboard").json()
    assert [k["label"] for k in boss_view["kpis"]] == ["Nouveaux contacts", "Devis faits", "Signés", "Montant signé"]
    assert boss_view["team"] and seller_view["team"] == [] and "Vos clients" in seller_view["caption"]
    assert team.get("/api/dashboard", params={"days": 7}).status_code == 400


def test_space_of_a_lost_and_of_a_finished_project():
    visitor, base = open_space(new_customer("Client Arrêté", "22 121 212", status="lost"))
    assert visitor.get(base).json()["step"]["lost"] is True
    visitor, base = open_space(new_customer("Client Terminé", "22 343 434", status="paid"))
    step = visitor.get(base).json()["step"]
    assert (step["position"], step["total"], step["after"]) == (7, 7, "")


def test_typed_text_comes_back_as_written():
    """The API never turns text into HTML; React shows it as text (it escapes everything)."""
    cid = new_customer('<img src=x onerror="alert(1)"> Pirate', "22 989 898")
    visitor, base = open_space(cid)
    visitor.post(f"{base}/question", json={"text": "<script>alert('x')</script> combien ?"})
    file = team.get(f"/api/customers/{cid}").json()
    assert file["name"].startswith("<img") and file["messages"][0]["body"].startswith("<script>")


def test_devis_roof_360_photo_is_added_to_the_file_and_shown_at_the_next_devis():
    cid = typed_offer(None, "Toit Essai", "00 777 123")["customer_id"]
    assert team.get(f"/api/offer/start?customer={cid}").json()["roof"] is None
    url = f"/api/customers/{cid}/documents"
    square = team.post(url, headers=FILES, data={"doc_type": "roof_360"}, files={"file": ("toit.png", photo(600, 600))})
    assert square.status_code == 400 and "360" in square.json()["detail"]
    ok = team.post(url, headers=FILES, data={"doc_type": "roof_360"}, files={"file": ("toit.png", photo(1200, 600))})
    assert ok.status_code == 200
    roof = team.get(f"/api/offer/start?customer={cid}").json()["roof"]
    assert roof and team.get(f"{url}/{roof}/pano").status_code == 200
    assert team.post(url, headers=FILES, data={"doc_type": "autre"}, files={"file": ("a.png", photo())}).status_code == 400


def test_roof_read_by_the_ai_limits_the_sizes_of_the_devis(monkeypatch):
    seen = {}

    def fake_read_roof(data, panel_watt):
        seen["watt"] = panel_watt
        return {"roof_type": "terrasse", "usable_area_m2": 18.0, "max_panels": 4, "rows": 1, "panels_per_row": 4,
                "obstacles": ["citerne"], "shading": "aucune", "shading_source": "", "placement": "Au fond.",
                "confidence": "moyenne"}

    monkeypatch.setattr(main, "read_roof", fake_read_roof)
    roof = team.post("/api/offer/roof", headers=FILES, files={"photo": ("toit.png", photo(1200, 600))})
    assert roof.status_code == 200 and roof.json()["max_panels"] == 4 and seen["watt"] > 0
    flat = team.post("/api/offer/roof", headers=FILES, files={"photo": ("toit.png", photo(600, 600))})
    assert flat.status_code == 400

    empty = team.get("/api/offer/start").json()["empty"]["bill"]
    edit = {"kwh": 700, "months": 2, "kva": 6, "end": "2026-10-31"}
    free = team.post("/api/offer/preview", json={"bill": empty, "edit": edit}).json()
    limited = team.post("/api/offer/preview", json={"bill": empty, "edit": edit, "roof_panels": 4}).json()
    assert free["roof_note"] == "" and "4 panneaux" in limited["roof_note"]
    assert all(o["system"].startswith(("1 ", "2 ", "3 ", "4 ")) for o in limited["options"])

    saved = team.post("/api/offers", json={"bill": limited["bill"], "choice": len(limited["options"]) - 1,
                                           "name": "Toit Limité", "phone": "00 444 555", "roof_panels": 4}).json()
    with connect() as conn:
        assert repo.latest_offer(conn, saved["customer_id"])["panels"] <= 4


def test_roof_already_in_the_file_is_read_by_its_document(monkeypatch):
    monkeypatch.setattr(main, "read_roof", lambda data, watt: {"max_panels": 6})
    cid = new_customer("Toit Dossier", "00 555 666")
    team.post(f"/api/customers/{cid}/documents", headers=FILES, data={"doc_type": "roof_360"},
              files={"file": ("toit.png", photo(1200, 600))})
    doc = team.get(f"/api/offer/start?customer={cid}").json()["roof"]
    ok = team.post("/api/offer/roof", headers=FILES, files=fields(customer_id=cid, document_id=doc))
    assert ok.status_code == 200 and ok.json()["max_panels"] == 6
    other = new_customer("Autre Client", "00 555 777")
    assert team.post("/api/offer/roof", headers=FILES, files=fields(customer_id=other, document_id=doc)).status_code == 404
