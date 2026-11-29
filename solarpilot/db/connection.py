"""SQLite connection. Creates the tables on first run and upgrades databases made by older versions."""
import secrets
import sqlite3
from datetime import datetime
from pathlib import Path

from solarpilot.config import DB_PATH, DEFAULT_COMPANY_ID
from solarpilot.core.stages import LOST, OLD_KEYS, OLD_LABELS, STAGES

SCHEMA_PATH = Path(__file__).with_name("schema.sql")

# Columns added after the first version: (table, column, definition).
MIGRATIONS = [
    ("company", "slug", "TEXT"),
    ("company", "created_at", "TEXT"),
    ("company", "password_hash", "TEXT"),
    ("customer", "company_id", "INTEGER NOT NULL DEFAULT 1"),
    ("customer", "notes", "TEXT NOT NULL DEFAULT ''"),
    ("customer", "token", "TEXT"),
    ("customer", "salesperson", "TEXT NOT NULL DEFAULT ''"),
    ("customer", "source", "TEXT NOT NULL DEFAULT ''"),
    ("customer", "temperature", "TEXT NOT NULL DEFAULT ''"),
    ("customer", "temperature_reason", "TEXT NOT NULL DEFAULT ''"),
    ("customer", "lead_answers_json", "TEXT NOT NULL DEFAULT '{}'"),
    ("customer", "next_action", "TEXT NOT NULL DEFAULT ''"),
    ("customer", "next_action_date", "TEXT"),
    ("customer", "stage_since", "TEXT"),
    ("customer", "bill_after_dt", "REAL"),
    ("offer", "company_id", "INTEGER NOT NULL DEFAULT 1"),
    ("offer", "published", "INTEGER NOT NULL DEFAULT 1"),   # devis made before: already visible
    ("document", "company_id", "INTEGER NOT NULL DEFAULT 1"),
    ("document", "detected_type", "TEXT"),
    ("document", "sent_by", "TEXT NOT NULL DEFAULT 'installer'"),
    ("document", "created_at", "TEXT"),
    ("message", "company_id", "INTEGER NOT NULL DEFAULT 1"),
    ("message", "sender", "TEXT NOT NULL DEFAULT 'customer'"),
    ("message", "body", "TEXT NOT NULL DEFAULT ''"),
    ("message", "needs_installer", "INTEGER NOT NULL DEFAULT 0"),
    ("message", "created_at", "TEXT"),
    ("activity", "company_id", "INTEGER NOT NULL DEFAULT 1"),
    ("activity", "actor", "TEXT NOT NULL DEFAULT ''"),
    ("activity", "stage", "TEXT"),
]

INDEXES = [
    "CREATE INDEX IF NOT EXISTS idx_customer_company ON customer(company_id, status)",
    "CREATE UNIQUE INDEX IF NOT EXISTS idx_customer_token ON customer(token)",
    "CREATE UNIQUE INDEX IF NOT EXISTS idx_company_slug ON company(slug)",
    "CREATE INDEX IF NOT EXISTS idx_activity_customer ON activity(customer_id)",
    "CREATE INDEX IF NOT EXISTS idx_message_customer ON message(customer_id)",
    "CREATE INDEX IF NOT EXISTS idx_document_customer ON document(customer_id)",
]


def connect(db_path: Path | str = DB_PATH) -> sqlite3.Connection:
    """A plain connection to a database already set up by get_connection (one per app session).
    A busy database is waited for up to 5 seconds instead of failing."""
    conn = sqlite3.connect(db_path, check_same_thread=False, timeout=5)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def get_connection(db_path: Path | str = DB_PATH) -> sqlite3.Connection:
    """Connection that also creates the tables and upgrades an older database."""
    conn = connect(db_path)
    conn.execute("PRAGMA journal_mode = WAL")      # readers never block the writer
    conn.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))
    _upgrade(conn)
    for sql in INDEXES:
        conn.execute(sql)
    conn.commit()
    return conn


def _upgrade(conn: sqlite3.Connection) -> None:
    for table, column, definition in MIGRATIONS:
        columns = {row["name"] for row in conn.execute(f"PRAGMA table_info({table})")}
        if column not in columns:
            conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")
    # Stage changes written before the stage key was stored: the key comes from the text.
    labels = {s.label: s.key for s in [*STAGES, LOST]} | OLD_LABELS
    for label, key in labels.items():
        conn.execute("UPDATE activity SET stage=? WHERE kind='stage' AND stage IS NULL"
                     " AND (text=? OR text LIKE ?)", (key, f"Étape : {label}", f"Étape : {label} (%"))
    for old, new in OLD_KEYS.items():
        conn.execute("UPDATE customer SET status=? WHERE status=?", (new, old))
    # Customers created before the customer space get their private link now.
    for row in conn.execute("SELECT id FROM customer WHERE token IS NULL OR token = ''").fetchall():
        conn.execute("UPDATE customer SET token=? WHERE id=?", (secrets.token_urlsafe(16), row["id"]))
    conn.execute("UPDATE customer SET stage_since=COALESCE(last_contact_at, created_at) WHERE stage_since IS NULL")
    # The demo company always exists, so every record has an owner.
    conn.execute("INSERT OR IGNORE INTO company (id, name, slug, created_at) VALUES (?, ?, ?, ?)",
                 (DEFAULT_COMPANY_ID, "Mon entreprise solaire", "demo",
                  datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
    conn.execute("UPDATE company SET slug='demo' WHERE id=? AND (slug IS NULL OR slug='')",
                 (DEFAULT_COMPANY_ID,))
