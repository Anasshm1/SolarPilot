-- One database for all installer companies: every record has a company_id.

CREATE TABLE IF NOT EXISTS company (
    id            INTEGER PRIMARY KEY,
    name          TEXT NOT NULL,
    logo          TEXT,
    phone         TEXT,
    settings_json TEXT,
    slug          TEXT,            -- address of the company website: /Site?c=<slug>
    password_hash TEXT,            -- unused (replaced by the team accounts below)
    created_at    TEXT
);

CREATE TABLE IF NOT EXISTS customer (
    id                 INTEGER PRIMARY KEY,
    company_id         INTEGER NOT NULL DEFAULT 1 REFERENCES company(id),
    name               TEXT NOT NULL,
    phone              TEXT,
    address            TEXT,
    steg_ref           TEXT,
    region             TEXT,
    status             TEXT NOT NULL DEFAULT 'offer_sent',
    lost_reason        TEXT,
    notes              TEXT NOT NULL DEFAULT '',
    last_contact_at    TEXT,
    created_at         TEXT NOT NULL DEFAULT (datetime('now')),
    token              TEXT,         -- secret of the customer space link
    salesperson        TEXT NOT NULL DEFAULT '',
    source             TEXT NOT NULL DEFAULT '',
    temperature        TEXT NOT NULL DEFAULT '',
    temperature_reason TEXT NOT NULL DEFAULT '',
    lead_answers_json  TEXT NOT NULL DEFAULT '{}',
    next_action        TEXT NOT NULL DEFAULT '',
    next_action_date   TEXT,
    stage_since        TEXT,
    bill_after_dt      REAL          -- STEG bill after installation, typed by the customer
);

CREATE TABLE IF NOT EXISTS offer (
    id          INTEGER PRIMARY KEY,
    company_id  INTEGER NOT NULL DEFAULT 1,
    customer_id INTEGER NOT NULL REFERENCES customer(id),
    bill_json   TEXT,
    usage_json  TEXT,
    roof_json   TEXT,                -- unused (roof checker dropped)
    kwp         REAL,
    panels      INTEGER,
    price       REAL,
    subsidy     REAL,
    savings     REAL,
    payback     REAL,
    pdf_path    TEXT,
    created_at  TEXT NOT NULL DEFAULT (datetime('now')),
    published   INTEGER NOT NULL DEFAULT 0   -- 1: shown in the customer space ("Mon étude")
);

CREATE TABLE IF NOT EXISTS document (
    id            INTEGER PRIMARY KEY,
    company_id    INTEGER NOT NULL DEFAULT 1,
    customer_id   INTEGER NOT NULL REFERENCES customer(id),
    type          TEXT NOT NULL,
    file_path     TEXT,               -- NULL once deleted (finished file)
    check_status  TEXT,               -- ok | warning
    check_notes   TEXT,
    detected_type TEXT,
    sent_by       TEXT NOT NULL DEFAULT 'installer',   -- installer | customer
    created_at    TEXT
);

-- Problems reported by the customer after installation.
CREATE TABLE IF NOT EXISTS problem (
    id          INTEGER PRIMARY KEY,
    company_id  INTEGER NOT NULL DEFAULT 1,
    customer_id INTEGER NOT NULL REFERENCES customer(id),
    kind        TEXT NOT NULL,
    text        TEXT NOT NULL DEFAULT '',
    photo_path  TEXT,
    created_at  TEXT NOT NULL,
    solved_at   TEXT
);

-- Reviews left by customers after installation. Shown on the website only once the installer
-- publishes them (status: new -> shown | hidden).
CREATE TABLE IF NOT EXISTS review (
    id          INTEGER PRIMARY KEY,
    company_id  INTEGER NOT NULL DEFAULT 1,
    customer_id INTEGER NOT NULL UNIQUE REFERENCES customer(id),
    stars       INTEGER NOT NULL,
    text        TEXT NOT NULL DEFAULT '',
    status      TEXT NOT NULL DEFAULT 'new',
    created_at  TEXT NOT NULL
);

-- Conversation between the customer, the agent and the installer.
CREATE TABLE IF NOT EXISTS message (
    id              INTEGER PRIMARY KEY,
    company_id      INTEGER NOT NULL DEFAULT 1,
    customer_id     INTEGER NOT NULL REFERENCES customer(id),
    question        TEXT,             -- unused (first version)
    draft_answer    TEXT,             -- unused (first version)
    final_answer    TEXT,             -- unused (first version)
    approved        INTEGER NOT NULL DEFAULT 0,
    sender          TEXT NOT NULL DEFAULT 'customer',   -- customer | agent | installer
    body            TEXT NOT NULL DEFAULT '',
    needs_installer INTEGER NOT NULL DEFAULT 0,
    created_at      TEXT
);

-- Everything that happens to a customer, shown as a timeline (internal, never shown to the customer).
CREATE TABLE IF NOT EXISTS activity (
    id          INTEGER PRIMARY KEY,
    company_id  INTEGER NOT NULL DEFAULT 1,
    customer_id INTEGER NOT NULL REFERENCES customer(id),
    kind        TEXT NOT NULL,      -- created | offer | stage | note | document | message | followup | next_action | info
    text        TEXT NOT NULL,
    actor       TEXT NOT NULL DEFAULT '',   -- team member who did it ('' = customer, website or system)
    created_at  TEXT NOT NULL,
    stage       TEXT                        -- for kind 'stage': the stage key (dashboard numbers)
);

-- Daily counters for the limits on public pages (see config.DAILY_LIMITS).
CREATE TABLE IF NOT EXISTS quota_usage (
    company_id INTEGER NOT NULL,
    day        TEXT NOT NULL,
    key        TEXT NOT NULL,
    count      INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (company_id, day, key)
);

-- Team accounts: each person logs in with their own name and password.
CREATE TABLE IF NOT EXISTS team_member (
    id            INTEGER PRIMARY KEY,
    company_id    INTEGER NOT NULL DEFAULT 1 REFERENCES company(id),
    name          TEXT NOT NULL COLLATE NOCASE,   -- Sami = sami
    role          TEXT NOT NULL DEFAULT 'sales',   -- owner (responsable) | sales (commercial)
    password_hash TEXT NOT NULL,                   -- salted hash, see solarpilot/security.py
    active        INTEGER NOT NULL DEFAULT 1,      -- 0 = cannot log in any more
    created_at    TEXT NOT NULL,
    UNIQUE (company_id, name)
);
