"""Paths, environment variables and constants."""
import os
from pathlib import Path

from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data"
PROMPTS_DIR = ROOT_DIR / "prompts"
# SOLARPILOT_STORAGE lets the tests use a temporary folder.
STORAGE_DIR = Path(os.getenv("SOLARPILOT_STORAGE", ROOT_DIR / "storage"))
DB_PATH = STORAGE_DIR / "solarpilot.db"
UPLOADS_DIR = STORAGE_DIR / "uploads"
PDF_DIR = STORAGE_DIR / "pdf"
LLM_LOG_PATH = STORAGE_DIR / "llm_calls.csv"
LLM_MODELS_PATH = DATA_DIR / "llm_models.json"

# Loads the API keys (ANTHROPIC_API_KEY, OPENAI_API_KEY, GEMINI_API_KEY, MISTRAL_API_KEY)
# into the environment, where each provider SDK reads its own key.
load_dotenv(ROOT_DIR / ".env")

LLM_PROVIDER = os.getenv("LLM_PROVIDER", "")   # chosen after the benchmark
LLM_MODEL = os.getenv("LLM_MODEL", "")

LLM_CACHE_DIR = STORAGE_DIR / "llm_cache"     # AI answers saved by document hash

# One app for all installer companies; this week the demo uses company 1.
DEFAULT_COMPANY_ID = 1

# Daily limits on public pages, so bots cannot run up the AI bill (checked before each AI call).
DAILY_LIMITS = {
    "space_question": 15,      # questions sent from one customer's space, per day
    "space_upload": 20,        # documents sent from one customer's space, per day
    "document_check": 100,     # documents checked by the AI for one installer, per day
    "roof_check": 100,         # roofs read by the AI from a 360° photo for one installer, per day
    "site_contact": 30,        # contact requests left on one installer's website, per day
    "space_code": 5,           # wrong access codes on one customer's link, per day (then locked)
    "space_referral": 5,       # neighbours recommended from one customer's space, per day
    "space_problem": 5,        # problems reported from one customer's space, per day
    "space_review": 5,         # reviews written from one customer's space, per day
    "site_space_request": 20,  # "send me my space link again" requests on one website, per day
    "site_visitor": 5,         # contact or space-link requests from one visitor (address), per day
    "login_fail": 20,          # wrong passwords for one team account, per day (then locked until tomorrow)
}
# Documents of finished files (paid or lost) are deleted after this many days.
DOCUMENT_RETENTION_DAYS = 90

IMAGE_MAX_SIDE = 1600         # photos are resized to this size before being sent to the LLM
FOLLOW_UP_DAYS = 3            # offers older than this without an answer appear on Today
# Dashboard: a file is "stuck" when it stays longer than this at a stage (days; to confirm
# with installers).
STUCK_DAYS = {"signed": 14, "file_complete": 7, "submitted": 45, "installed": 30}

# Stages are defined in solarpilot/core/stages.py.
LEAD_SOURCES = ["Site web", "Facebook", "Bouche à oreille", "Recommandation", "Visite", "Téléphone", "Autre"]

# Address of the app on a real server (customer space links), e.g. https://app.solarpilot.tn.
# Leave it empty on a PC: solarpilot/network.py then finds the PC's current Wi-Fi address.
PUBLIC_BASE_URL = os.getenv("PUBLIC_BASE_URL", "").rstrip("/")

# HTTPS on the PC itself (both servers): paths to a certificate and its private key (PEM).
# Empty = plain HTTP. On a real server, Nginx does HTTPS instead (deploy/nginx.conf).
SSL_CERT = os.getenv("SOLARPILOT_SSL_CERT", "")
SSL_KEY = os.getenv("SOLARPILOT_SSL_KEY", "")

for _d in (STORAGE_DIR, UPLOADS_DIR, PDF_DIR, LLM_CACHE_DIR):
    _d.mkdir(parents=True, exist_ok=True)
