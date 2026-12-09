"""The installer's public website, served next to the CRM and reading the same database.

The website attracts, the CRM decides: it shows who the installer is, how they work, their services,
photos, published reviews and numbers measured on real files. Never a price or an offer.
A visitor leaves a contact (-> new contact in the CRM) or asks for their customer space link again.

Run:  python -m solarpilot.website.server      (port 8600, or SOLARPILOT_SITE_PORT)
Address: http://<PC address>:8600/  (demo company) or /?c=<company slug>
"""
import json
import os
import re
from pathlib import Path

import tornado.ioloop
import tornado.web

from solarpilot.config import DAILY_LIMITS, DEFAULT_COMPANY_ID, SSL_CERT, SSL_KEY
from solarpilot.db import repositories as repo
from solarpilot.db.connection import get_connection
from solarpilot.formatting import clean_phone
from solarpilot.models import Settings
from solarpilot.network import public_base_url, scheme, site_port, site_url
from solarpilot.output.whatsapp import wa_link

HERE = Path(__file__).parent
COLOR = re.compile(r"^#[0-9a-fA-F]{6}$")
IMAGE_TYPES = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp"}
SPACE_ANSWER = ("Si votre numéro est chez nous, votre conseiller vous renvoie le lien de votre espace "
                "sur WhatsApp.")


def color(value: str, default: str) -> str:
    """Only a plain #rrggbb reaches the page's CSS."""
    return value if COLOR.match(value or "") else default


def ink_on(background: str) -> str:
    """Dark or white text, whichever reads better on this color (WCAG relative luminance)."""
    def channel(c: int) -> float:
        c /= 255
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (channel(int(background[i:i + 2], 16)) for i in (1, 3, 5))
    luminance = 0.2126 * r + 0.7152 * g + 0.0722 * b
    return "#111827" if (luminance + 0.05) / 0.05 > 1.05 / (luminance + 0.05) else "#FFFFFF"


def lines(text: str) -> list[dict]:
    """'Title : description' per line -> [{title, text}] (a line without ':' is a title only)."""
    items = []
    for line in (text or "").splitlines():
        title, _, rest = line.partition(":")
        if title.strip():
            rest = rest.strip()
            items.append({"title": title.strip(), "text": rest[:1].upper() + rest[1:]})
    return items


def site_data(conn, company_id: int) -> dict:
    """Everything the website shows. Also served as JSON at /api/site."""
    s: Settings = repo.get_settings(conn, company_id)
    main = color(s.site_color, "#F97316")
    second = color(s.site_color2, "#1F2937")
    photos = [i for i, p in enumerate(s.site_photos) if Path(p).is_file()]
    return {
        "company": s.company_name,
        "tagline": s.site_tagline,
        "about": s.site_about,
        "steps": lines(s.site_steps),
        "services": lines(s.site_services),
        "zones": [z.strip() for z in s.site_zone.split(",") if z.strip()],
        "years": s.site_years or 0,
        "numbers": repo.site_numbers(conn, company_id),
        "reviews": repo.public_reviews(conn, company_id),
        "photos": photos,
        "has_logo": bool(s.logo_path and Path(s.logo_path).is_file()),
        "phone": s.phone,
        "whatsapp": wa_link(s.phone, "Bonjour, je voudrais des informations sur les panneaux solaires.")
                    if s.phone else "",
        "colors": {"main": main, "main_ink": ink_on(main), "second": second, "second_ink": ink_on(second)},
    }


class Base(tornado.web.RequestHandler):
    def initialize(self, conn):
        self.conn = conn
        repo.set_actor("")                     # public page: nobody of the team acts here

    @property
    def company_id(self) -> int:
        return repo.get_company_by_slug(self.conn, self.get_query_argument("c", "")) or DEFAULT_COMPANY_ID

    def set_default_headers(self):
        self.set_header("X-Content-Type-Options", "nosniff")
        self.set_header("Referrer-Policy", "same-origin")

    def body(self) -> dict:
        """JSON body only: a form on another website cannot post JSON here without the browser asking first."""
        if not self.request.headers.get("Content-Type", "").startswith("application/json"):
            raise tornado.web.HTTPError(415)
        try:
            data = json.loads(self.request.body or b"{}")
        except ValueError:
            raise tornado.web.HTTPError(400)
        if not isinstance(data, dict):
            raise tornado.web.HTTPError(400)
        return data

    def answer(self, ok: bool, message: str) -> None:
        self.set_status(200 if ok else 400)
        self.finish({"ok": ok, "message": message})

    def allowed(self, key: str) -> bool:
        """The day's limit per visitor first, so one robot cannot use up the website's limit for everyone."""
        # remote_ip: the visitor on the Wi-Fi, or behind Nginx the X-Real-IP it sets (SOLARPILOT_BEHIND_PROXY)
        return (repo.use_quota(self.conn, f"{key}:{self.request.remote_ip}", DAILY_LIMITS["site_visitor"],
                               self.company_id)
                and repo.use_quota(self.conn, key, DAILY_LIMITS[key], self.company_id))


class Page(Base):
    def get(self):
        slug = self.get_query_argument("c", "")
        known = repo.get_company_by_slug(self.conn, slug) is not None        # only a real slug goes back in links
        self.render("site.html", d=site_data(self.conn, self.company_id), query=f"?c={slug}" if known else "")


class SiteApi(Base):
    def get(self):
        self.finish(site_data(self.conn, self.company_id))


class Media(Base):
    """Only the installer's logo and website photos, by number: never a path from the visitor."""
    def get(self, kind: str, number: str = ""):
        s = repo.get_settings(self.conn, self.company_id)
        path = s.logo_path if kind == "logo" else None
        if kind == "photo" and number.isdigit() and int(number) < len(s.site_photos):
            path = s.site_photos[int(number)]
        if not path or not Path(path).is_file() or Path(path).suffix.lower() not in IMAGE_TYPES:
            raise tornado.web.HTTPError(404)
        self.set_header("Content-Type", IMAGE_TYPES[Path(path).suffix.lower()])
        self.set_header("Cache-Control", "public, max-age=600")
        self.finish(Path(path).read_bytes())


class Leads(Base):
    """'Être rappelé': a new contact in the CRM. The same answer for everyone, and never the space link:
    the team sends it on WhatsApp, so typing someone else's number gives nothing."""
    def post(self):
        data = self.body()
        name = " ".join(str(data.get("name", "")).split())[:80]
        city = " ".join(str(data.get("city", "")).split())[:60]
        phone = clean_phone(str(data.get("phone", "")))
        if data.get("website"):                # hidden field: only robots fill it
            return self.answer(True, "Merci !")
        if len(name) < 2 or not phone:
            return self.answer(False, "Entrez votre nom et un numéro de téléphone tunisien (8 chiffres).")
        if data.get("consent") is not True:
            return self.answer(False, "Cochez la case pour que nous puissions vous appeler.")
        if not self.allowed("site_contact"):
            return self.answer(False, "Beaucoup de demandes aujourd'hui. Écrivez-nous sur WhatsApp.")
        s = repo.get_settings(self.conn, self.company_id)
        repo.create_lead(self.conn, name, phone, {}, None, s.region, self.company_id, address=city)
        self.answer(True, f"Merci ! {s.advisor_name or s.company_name} vous appelle très bientôt et vous envoie "
                          "le lien de votre espace sur WhatsApp.")


class SpaceRequest(Base):
    """'Espace client': the link is private, so it is sent again by the team on WhatsApp.
    Same answer whether the number is known or not: the website never tells who is a customer."""
    def post(self):
        phone = clean_phone(str(self.body().get("phone", "")))
        if not phone:
            return self.answer(False, "Entrez votre numéro de téléphone (8 chiffres).")
        if not self.allowed("site_space_request"):
            return self.answer(False, "Beaucoup de demandes aujourd'hui. Écrivez-nous sur WhatsApp.")
        if c := repo.find_customer(self.conn, phone, company_id=self.company_id):
            repo.add_message(self.conn, c.id, "customer", "Demande depuis le site : renvoyez-moi le lien de mon "
                                                          "espace client.", needs_installer=True)
        self.answer(True, SPACE_ANSWER)


def make_app(conn=None) -> tornado.web.Application:
    conn = conn or get_connection()
    args = {"conn": conn}
    return tornado.web.Application([
        (r"/", Page, args),
        (r"/api/site", SiteApi, args),
        (r"/api/leads", Leads, args),
        (r"/api/space-link", SpaceRequest, args),
        (r"/media/(logo)", Media, args),
        (r"/media/(photo)/(\d+)", Media, args),
    ], template_path=str(HERE), compress_response=True)


def main() -> None:
    # only small JSON forms come in; tornado's default limit (100 MB) lets one visitor fill the memory
    tls = {"certfile": SSL_CERT, "keyfile": SSL_KEY} if scheme() == "https" else None
    # behind Nginx, the visitor's address comes in X-Real-IP; never trust that header without a proxy
    behind_proxy = os.getenv("SOLARPILOT_BEHIND_PROXY") == "1"
    make_app().listen(site_port(), address="0.0.0.0", max_body_size=64 * 1024, ssl_options=tls,
                      xheaders=behind_proxy)
    print(f"Site web : {site_url()}   (CRM : {public_base_url()})")
    tornado.ioloop.IOLoop.current().start()


if __name__ == "__main__":
    main()
