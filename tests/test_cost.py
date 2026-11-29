"""Cost and data rules: AI answers saved, daily limits, lead sorting without AI, old documents deleted."""
import io
import os
import time
from datetime import date, datetime, timedelta

import pytest
from PIL import Image

from solarpilot import config
from solarpilot.core.leads import score_lead
from solarpilot.db import repositories as repo
from solarpilot.db.connection import get_connection
from solarpilot.files import save_upload
from solarpilot.llm import cache, providers
from solarpilot.llm.client import LLMClient
from solarpilot.models import Customer, DocumentCheck


def jpeg() -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", (50, 50), "white").save(buffer, format="JPEG")
    return buffer.getvalue()


# ---------- AI answers saved ----------

def test_same_document_is_read_only_once(monkeypatch):
    calls = []

    def fake_call(provider, model, prompt, images, json_schema=None, options=None):
        calls.append(prompt)
        return providers.RawResult('{"kwh": 400}', 100, 10, model)

    monkeypatch.setattr(providers, "call", fake_call)
    client = LLMClient("google", "gemini-3.5-flash-lite", log_path=None)
    image = jpeg()
    first = client.complete_json("read this bill (cache test)", [image], {"type": "object"}, cache=True)
    second = client.complete_json("read this bill (cache test)", [image], {"type": "object"}, cache=True)
    assert first == second == {"kwh": 400}
    assert len(calls) == 1
    client.complete_json("read this bill (cache test)", [image], {"type": "object"})   # cache off
    assert len(calls) == 2


def test_cache_key_depends_on_the_document(monkeypatch):
    calls = []
    monkeypatch.setattr(providers, "call",
                        lambda *a, **k: calls.append(1) or providers.RawResult("{}", 1, 1, "m"))
    client = LLMClient("google", "gemini-3.5-flash-lite", log_path=None)
    other = io.BytesIO()
    Image.new("RGB", (60, 50), "black").save(other, format="JPEG")
    client.complete_json("doc key test", [jpeg()], cache=True)
    client.complete_json("doc key test", [other.getvalue()], cache=True)
    assert len(calls) == 2


# ---------- daily limits ----------

def test_daily_limit():
    c = get_connection(":memory:")
    assert repo.use_quota(c, "site_contact", 2)
    assert repo.use_quota(c, "site_contact", 2)
    assert not repo.use_quota(c, "site_contact", 2)           # limit reached
    assert repo.use_quota(c, "site_space_request", 2)            # other key
    assert repo.use_quota(c, "site_contact", 2, company_id=2)  # other company
    assert repo.use_quota(c, "site_contact", 2, today=date.today() + timedelta(days=1))


# ---------- lead sorting (rules, no AI) ----------

@pytest.mark.parametrize("answers, kwh, expected", [
    ({"owner": "no", "timing": "now"}, 5000, "cold"),          # tenant
    ({"owner": "yes", "roof": "no", "timing": "now"}, 5000, "cold"),
    ({"owner": "yes", "roof": "yes", "timing": "now"}, 2000, "hot"),
    ({"owner": "yes", "roof": "yes", "timing": "soon"}, 4000, "hot"),
    ({"owner": "yes", "roof": "yes", "timing": "soon"}, 2000, "warm"),
    ({"owner": "yes", "roof": "unknown", "timing": "later"}, None, "warm"),
    ({"owner": "yes", "timing": "info"}, 2000, "cold"),
    ({"owner": "yes", "timing": "later"}, 800, "cold"),
])
def test_score_lead(answers, kwh, expected):
    temperature, reason = score_lead(answers, kwh)
    assert temperature == expected
    assert reason.endswith(".")


def test_a_contact_with_nothing_known_gets_no_label():
    assert score_lead({}) == ("", "") == score_lead({"roof": "unknown"}, 2000)


# ---------- uploads and retention ----------

def test_upload_is_stored_without_the_customer_name(tmp_path):
    path = save_upload(1, 7, "cin", "CIN Ali Ben Salah.JPG", jpeg())
    assert path.parent.parts[-2:] == ("1", "7")
    assert path.name.startswith("cin_") and path.suffix == ".jpg" and "Ali" not in path.name
    with pytest.raises(ValueError):
        save_upload(1, 7, "cin", "virus.exe", b"x")


def test_upload_content_must_match_its_type():
    with pytest.raises(ValueError):
        save_upload(1, 7, "contract", "contrat.pdf", b"<html>not a pdf</html>")
    with pytest.raises(ValueError):
        save_upload(1, 7, "cin", "cin.jpg", b"not an image")
    with pytest.raises(ValueError):
        save_upload(1, 7, "cin", "cin.jpg", b"x" * (10 * 1024 * 1024 + 1))
    assert save_upload(1, 7, "contract", "contrat.pdf", b"%PDF-1.4 test").suffix == ".pdf"


def test_old_ai_answers_are_deleted():
    cache.put("purge_test_old", {"name": "x"})
    cache.put("purge_test_new", {"name": "y"})
    long_ago = time.time() - 100 * 86400
    os.utime(config.LLM_CACHE_DIR / "purge_test_old.json", (long_ago, long_ago))
    assert cache.purge(90) == 1
    assert cache.get("purge_test_old") is None and cache.get("purge_test_new") == {"name": "y"}


def test_documents_of_finished_files_are_deleted(tmp_path):
    c = get_connection(":memory:")
    done = Customer(None, "Fini", "", "", "", "", status="paid")
    active = Customer(None, "En cours", "", "", "", "", status="signed")
    repo.save_customer(c, done)
    repo.save_customer(c, active)
    files = []
    for customer in (done, active):
        f = tmp_path / f"doc_{customer.id}.jpg"
        f.write_bytes(b"x")
        files.append(f)
        repo.save_document(c, customer.id, DocumentCheck("cin", "ok"), str(f))
    old = (datetime.now() - timedelta(days=100)).strftime(repo.NOW_FORMAT)
    c.execute("UPDATE customer SET stage_since=?", (old,))

    assert repo.purge_finished_documents(c, 90) == 1
    assert not files[0].exists() and files[1].exists()
    assert repo.list_documents(c, done.id)[0]["file_path"] is None
    assert repo.purge_finished_documents(c, 90) == 0               # nothing left to delete


def test_devis_pdf_of_finished_files_is_deleted(tmp_path):
    c = get_connection(":memory:")
    done = Customer(None, "Fini", "", "", "", "", status="lost")
    repo.save_customer(c, done)
    pdf = tmp_path / "devis.pdf"
    pdf.write_bytes(b"%PDF-")
    c.execute("INSERT INTO offer (company_id, customer_id, bill_json, usage_json, kwp, panels, price, subsidy,"
              " savings, payback, pdf_path, created_at) VALUES (1, ?, '{}', '[]', 2, 4, 9000, 0, 60, 5, ?, '')",
              (done.id, str(pdf)))
    c.execute("UPDATE customer SET stage_since=?", ((datetime.now() - timedelta(days=100)).strftime(repo.NOW_FORMAT),))
    assert repo.purge_finished_documents(c, 90) == 1
    assert not pdf.exists() and repo.latest_offer(c, done.id)["pdf_path"] == ""
