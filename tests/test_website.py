"""The installer website (solarpilot/website): page, contact form -> CRM, space link request, numbers, reviews."""
import json
import tempfile
from dataclasses import replace
from pathlib import Path

from PIL import Image
from tornado.testing import AsyncHTTPTestCase

from solarpilot.config import DAILY_LIMITS
from solarpilot.core.offer import build_offers
from solarpilot.db import repositories as repo
from solarpilot.db.connection import get_connection
from solarpilot.models import BillData, Customer
from solarpilot.reference import default_settings
from solarpilot.website.server import color, ink_on, make_app


def bill(amount: float) -> BillData:
    return BillData.from_json({"is_steg_bill": True, "complete": True, "steg_ref": "1", "months": 2,
                               "period_start": "2026-08-01", "period_end": "2026-10-01",
                               "electricity_kwh": 400, "power_kva": 4, "amount_to_pay_dt": amount})


class Website(AsyncHTTPTestCase):
    def get_app(self):
        self.folder = Path(tempfile.mkdtemp(prefix="solarpilot_site_"))
        self.conn = get_connection(self.folder / "site.db")
        repo.save_settings(self.conn, replace(default_settings(), company_name="Soleil Test", phone="22 333 444",
                                              site_about="Nous posons <b>vos</b> panneaux."))
        return make_app(self.conn)

    def post(self, url: str, data: dict, content_type: str = "application/json"):
        return self.fetch(url, method="POST", body=json.dumps(data), headers={"Content-Type": content_type})

    def installed(self, name: str, before: float, after: float | None) -> Customer:
        c = Customer(None, name, "", "Skanès, Monastir", "", "Sousse", status="installed")
        repo.save_customer(self.conn, c)
        usage, offers = build_offers(bill(before), repo.get_settings(self.conn))
        repo.save_offer(self.conn, c.id, bill(before), usage, offers[-1], "", published=True)
        if after is not None:
            repo.save_bill_after(self.conn, c.id, after)
        return c

    def test_page_shows_the_installer_and_escapes_texts(self):
        page = self.fetch("/").body.decode()
        assert "Soleil Test" in page and "Comment nous travaillons" in page and "Nos services" in page
        assert "&lt;b&gt;vos&lt;/b&gt;" in page                              # texts never become HTML
        assert "kWc" not in page and "installations réalisées" not in page   # no price, no empty number
        assert json.loads(self.fetch("/api/site").body)["company"] == "Soleil Test"

    def test_contact_becomes_a_crm_lead_and_never_gives_the_space_link(self):
        sent = json.loads(self.post("/api/leads", {"name": "Visiteur  Site", "phone": "+216 98 765 431",
                                                   "city": "Sousse", "consent": True}).body)
        lead = repo.find_customer(self.conn, "98765431")
        assert (lead.name, lead.status, lead.source, lead.address) == ("Visiteur Site", "contact", "Site web", "Sousse")
        assert lead.temperature == ""                                        # no answers: no hot / warm / cold
        again = json.loads(self.post("/api/leads", {"name": "Autre", "phone": "98765431", "consent": True}).body)
        assert sent == again and sent["ok"] and "WhatsApp" in sent["message"]   # new or known: the same answer
        assert lead.token not in json.dumps(sent)                            # someone else's number gives nothing
        assert len(repo.list_customers(self.conn)) == 1                      # no duplicate

    def test_one_visitor_cannot_use_up_the_day_for_everyone(self):
        for i in range(DAILY_LIMITS["site_visitor"]):
            assert self.post("/api/leads", {"name": "Robot", "phone": f"2211100{i}", "consent": True}).code == 200
        refused = self.post("/api/leads", {"name": "Robot", "phone": "22111999", "consent": True})
        assert refused.code == 400 and "Beaucoup de demandes" in json.loads(refused.body)["message"]
        assert repo.quota_used(self.conn, "site_contact") == DAILY_LIMITS["site_visitor"]   # the rest stays for others

    def test_contact_is_refused_without_consent_json_or_human(self):
        assert self.post("/api/leads", {"name": "Sans Accord", "phone": "22111222"}).code == 400
        assert self.post("/api/leads", {"name": "Form", "phone": "22111222", "consent": True},
                         "application/x-www-form-urlencoded").code == 415    # not from another website's form
        assert self.post("/api/leads", {"name": "Robot", "phone": "22111222", "consent": True,
                                        "website": "http://spam"}).code == 200
        assert repo.list_customers(self.conn) == []

    def test_space_link_request_never_tells_who_is_a_customer(self):
        c = Customer(None, "Client Connu", "22 555 666", "", "", "Sousse", status="signed")
        repo.save_customer(self.conn, c)
        known = json.loads(self.post("/api/space-link", {"phone": "22555666"}).body)
        unknown = json.loads(self.post("/api/space-link", {"phone": "22999888"}).body)
        assert known == unknown and known["ok"] and c.token not in json.dumps(known)
        assert [c.id] == [x.id for x in repo.customers_waiting_answer(self.conn)]   # the team sends it again

    def test_average_saving_only_from_three_real_bills(self):
        self.installed("Amel Kéfi", 120, 30)
        self.installed("Fathi Ayari", 100, 40)
        self.installed("Sans Facture", 90, None)
        numbers = repo.site_numbers(self.conn)
        assert numbers["installations"] == 3 and numbers["average_saving_dt"] is None
        assert "d'économie par mois" not in self.fetch("/").body.decode()
        self.installed("Karim Trabelsi", 80, 50)
        numbers = repo.site_numbers(self.conn)
        assert numbers["average_saving_dt"] == round(((90 + 60 + 30) / 2) / 3)   # bills of 2 months
        assert "30 DT</b><span>d'économie par mois" in self.fetch("/").body.decode()

    def test_only_published_reviews_reach_the_website(self):
        amel = self.installed("MME AMEL KÉFI", 120, 30)
        repo.save_review(self.conn, amel.id, 5, "Très bon suivi")
        assert "Très bon suivi" not in self.fetch("/").body.decode()
        assert "Avis client à publier" in [r for _, r in repo.today_tasks(self.conn)]
        repo.set_review_status(self.conn, repo.get_review(self.conn, amel.id)["id"], "shown")
        page = self.fetch("/").body.decode()
        assert "Très bon suivi" in page and "Amel K. · Monastir" in page and "KÉFI" not in page
        repo.save_review(self.conn, amel.id, 2, "Changé")                    # a changed review waits again
        assert "Changé" not in self.fetch("/").body.decode()

    def test_media_serves_only_the_installer_images(self):
        logo = self.folder / "logo.png"
        Image.new("RGB", (40, 40), "orange").save(logo)
        repo.save_settings(self.conn, replace(repo.get_settings(self.conn), logo_path=str(logo),
                                              site_photos=[str(logo)]))
        assert self.fetch("/media/logo").code == 200 and self.fetch("/media/photo/0").code == 200
        assert self.fetch("/media/photo/1").code == 404
        assert self.fetch("/media/..%2F..%2Fsolarpilot.db").code == 404


def test_a_review_is_signed_with_the_governorate_never_the_street():
    assert repo.public_name("MME AMEL KEFI", "RUE IBN KHALDOUN CITE ERRIADH 4023 SOUSSE") == "Amel K. · Sousse"
    assert repo.public_name("Leïla", "Cité Ennasr 2, Ariana 2037") == "Leïla · Ariana"
    assert repo.public_name("Mr Karim Ben Salah", "Rue 12, Ksar Hellal") == "Karim S."   # not a governorate


def test_colors_are_safe_and_readable():
    assert color("#F97316", "#000000") == "#F97316"
    assert color("red;} body{display:none", "#000000") == "#000000"         # nothing else reaches the CSS
    assert ink_on("#F97316") == "#111827" and ink_on("#1F2937") == "#FFFFFF"


def test_links_switch_to_https_only_when_a_certificate_and_its_key_are_set(monkeypatch):
    from solarpilot import config, network
    monkeypatch.setattr(config, "PUBLIC_BASE_URL", "")
    monkeypatch.delenv("PUBLIC_SITE_URL", raising=False)
    monkeypatch.setattr(config, "SSL_CERT", "cert.pem")
    monkeypatch.setattr(config, "SSL_KEY", "")
    assert network.site_url().startswith("http://")
    monkeypatch.setattr(config, "SSL_KEY", "key.pem")
    assert network.site_url().startswith("https://") and network.public_base_url().startswith("https://")
