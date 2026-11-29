# SolarPilot – Code architecture

## 1. Principles

1. **Pure calculations apart.** Sizing, finance, stages and lead sorting are plain Python functions with no Streamlit, database or API inside, so they are easy to test.
2. **One way in to each external service.** The LLM is reached only through `llm/client.py`; SQLite only through `db/repositories.py`.
3. **Typed data between modules.** Modules exchange dataclasses (`models.py`), not loose dictionaries.
4. **Business rules in one place.** Tariffs, PROSOL rules (with their sources) and defaults are in `data/`; stages in `core/stages.py`; the document list in `core/documents.py`; prompts in `prompts/`; the assistant's knowledge in `data/docs/prosol_faq.md`.
5. **Rules before AI.** Lead sorting, document refusals and the assistant's escalations are rules in Python. The AI only helps, and never receives the customer's name.
6. **One database for all installer companies.** Every record has a `company_id`. Child records (offers, documents, messages, timeline) take it from their customer.

## 2. Package structure

```
SolarPilot/
├── app.py                       CRM home: today's tasks, customer list, new contact
├── pages/                       (page menu hidden; screens open each other with buttons)
│   ├── Customer.py              customer page: stage, next action, offer, documents and ZIP, messages, history
│   ├── Offer.py                 offer from a bill photo, for a new customer or an existing contact
│   ├── Settings.py              "Réglages", 4 tabs: Mon entreprise, Mon site, Mon équipe, Mon compte;
│   │                            a salesperson sees only "Mon compte"
│   └── Client.py                customer space (public, opened with the private link ?t=<token>)
├── solarpilot/
│   ├── config.py                paths, .env, daily limits, retention time
│   ├── network.py               address used in links: PUBLIC_BASE_URL, or the current Wi-Fi address
│   ├── models.py                dataclasses shared by all modules
│   ├── errors.py                application exceptions
│   ├── reference.py             loads data/*.json (tariffs, PROSOL, solar yield, defaults)
│   ├── formatting.py            money, names and phone numbers for screens, PDF and WhatsApp
│   ├── files.py                 uploads (type and content checked), ZIP of the whole file, deletion of old data
│   ├── security.py              password hash for team accounts (PBKDF2, salted)
│   ├── core/                    pure logic, no I/O
│   │   ├── stages.py            the 7 stages + Perdu: labels, customer texts, "depends on", WhatsApp
│   │   ├── documents.py         official PROSOL document list (STEG, Oct 2025), labels, help for customers
│   │   ├── leads.py             hot / warm / cold sorting by rules (no AI)
│   │   ├── usage.py             one bill -> 12 months
│   │   ├── sizing.py            2–3 system sizes, capped by the subscribed kVA
│   │   ├── finance.py           STEG bill, kWh from an amount, savings, subsidy (kit sizes), payback
│   │   └── offer.py             bill + settings -> usage and offers; savings range for the customer space
│   ├── llm/                     access to the LLM APIs
│   │   ├── client.py            LLMClient: the only class the rest of the code uses
│   │   ├── providers.py         one adapter per provider (Google used; Anthropic, OpenAI, Mistral kept)
│   │   ├── cache.py             saved answers by file hash, deleted after the retention time
│   │   ├── images.py            rotates and resizes photos; PDFs sent as they are
│   │   └── prompts.py           loads the prompt templates
│   ├── ai/                      features that use the LLM
│   │   ├── bill_reader.py       STEG bill photo -> BillData, plus checks of doubtful values
│   │   ├── paperwork.py         document check: type, readable, complete, signed, name (rules decide)
│   │   ├── rag.py               keyword search in the PROSOL FAQ (French, darija in Latin or Arabic letters)
│   │   └── agent.py             customer space assistant: rules -> FAQ, the rest to the installer's team
│   ├── db/
│   │   ├── schema.sql           tables
│   │   ├── connection.py        creates the tables, upgrades old databases
│   │   └── repositories.py      all reads and writes
│   ├── output/
│   │   ├── offer_pdf.py         one-page A4 offer
│   │   └── whatsapp.py          wa.me links and messages (offer, follow-up, stage, customer space)
│   ├── ui/
│   │   ├── components.py        labels and colors shared by the screens
│   │   └── state.py             session values, navigation, team login
│   └── website/
│       ├── server.py            installer website (public, port 8600): page, contact form -> CRM, space link request
│       └── site.html            the page; texts, colours and photos come from Réglages
├── prompts/                     bill_reader.txt, document_check.txt
├── data/                        tariffs.json, prosol.json, solar.json, defaults.json, llm_models.json,
│                                docs/prosol_faq.md, samples/ (real bills: private, never published)
├── storage/                     created at run time, never published: solarpilot.db, uploads/, pdf/,
│                                llm_cache/, llm_calls.csv
├── benchmarks/                  LLM comparison on the sample bills
├── scripts/                     start.py: CRM and website together; demo_data.py: fictional clients
└── tests/                       pytest (no network, no AI service, temporary storage)
```

## 3. Dependencies between packages

| Package | May import | Must not import |
|---|---|---|
| `core` | `models`, `config`, `reference`, `errors` | `streamlit`, `db`, `llm`, `ai` |
| `llm` | `models`, `config`, `errors` | `streamlit`, `db`, `ai` |
| `ai` | `llm`, `core`, `models`, `config`, `errors` | `streamlit`, `db` |
| `db` | `core`, `models`, `config`, `reference`, `security` | `streamlit`, `llm`, `ai` |
| `output` | `core`, `models`, `config`, `formatting`, `network` | `streamlit`, `db`, `llm` |
| `ui` | `streamlit`, `core`, `db` (connection and login only) | `llm`, `ai` |
| `pages`, `app.py` | everything except `llm` | – |

## 4. Main data models (`models.py`)

| Model | Content |
|---|---|
| `BillData` | Values read on the bill, each a `Field(value, uncertain)`: STEG reference, name, address, period, months, kWh, kVA, amount |
| `MonthlyUsage` | 12 monthly kWh values |
| `SystemOption` / `OfferResult` | System size; price, subsidy, net price, monthly savings, payback |
| `Settings` | Company, prices, advisor name, website texts and photos, AI document check switch (saved as JSON in `company`) |
| `Member` | Team account: name, role (`owner` = responsable, `sales` = commercial), active, password stamp |
| `Customer` | Contact details, stage and date, private link token, salesperson, source, hot/warm/cold, next action, `company_id` |
| `DocumentCheck` | Document type, status (ok, warning, rejected, missing), notes (with what the AI saw) |

## 5. Main functions

```python
# core
stages.next_stage(key) / stages.progress(key) / stages.stage_message(key, name, link)
leads.score_lead(answers, yearly_kwh) -> (temperature, reason)
offer.build_offers(bill, settings) -> (usage, offers)
offer.bill_from_amount(amount_dt, months, before_taxes=False) -> BillData   # customer space: before_taxes=True
offer.savings_range(bill, settings) -> (low, high, yearly_kwh)
finance.kit_category(yearly_kwh, prosol) / finance.kwh_for_amount(amount_dt, tariffs, before_taxes)
finance.electricity_total(monthly_kwh, tariffs, power_kva)   # the « TOTAL ÉLECTRICITÉ » line

# ai
bill_reader.read_bill(image) -> BillData               # AI answer cached by file hash
bill_reader.check_bill(bill) -> list[str]              # doubtful values
paperwork.check_document(data, expected, customer_name) -> DocumentCheck
rag.search(question, k) -> [(entry, score)]
agent.answer(question, settings, customer, missing_docs) -> Reply(text, needs_installer, source)

# db/repositories (every function takes the connection first)
save_customer, get_customer, get_customer_by_token, list_customers, update_status
create_lead                                            # website contact, no duplicate
set_next_action, complete_next_action, today_tasks, timeline, add_note
set_actor                                              # who acts, written in the timeline
save_offer, latest_offer
save_document, review_document, document_status, purge_finished_documents
add_message, list_messages, customers_waiting_answer
use_quota, quota_used                                  # daily limits (website, customer space, login)
add_first_owner, add_member, login, list_members, team_names,
set_member_password, set_member_active                 # team accounts
get_settings, save_settings

# files, network, output
files.file_zip(conn, customer, settings) -> bytes      # documents + offer + summary
network.public_base_url() -> str
offer_pdf.build_offer_pdf(customer, usage, options, settings, chosen) -> Path
whatsapp.offer_message / followup_message / stage_message / space_message / wa_link
```

## 6. Access and privacy

| Who | What they can open | Protection |
|---|---|---|
| Responsable | All CRM screens, settings, team accounts | Own account: name and password (PBKDF2, salted). Created at first use |
| Commercial | Home, customers, offers, "Mon compte" | Own account, created by the responsable; no access to the settings |
| Customer | Only their own space | Private link with a 128-bit random token |
| Visitor | The website | No login; daily limits per visitor and per website; never a price, never a space link |
| Anyone | Customer space with a wrong link | "Lien non valide", no data shown |

- A CRM session closes after 12 hours, when the account is deactivated, or when its password changes. The last active responsable cannot be deactivated.
- The timeline records who did each action.
- The customer space never shows internal notes, the timeline or other customers.
- The AI never receives the customer's name or phone: the name on a document is compared in Python.
- The website asks only name, phone and city, with consent. It gives the same answer for a new or a known number and never shows the space link: the team sends it on WhatsApp.
- Uploads: photo or PDF only, content checked, 10 MB maximum (25 MB for a 360° roof photo), file names without the customer's name. Every upload in the customer space goes through one check (`receive_file` in `pages/Client.py`).
- Daily limits per customer in the customer space (questions, uploads), per visitor and per company on the website, per account for wrong passwords (20, then locked until the next day), and for the AI document check.
- Once a day: documents of finished files and old AI answers are deleted after the retention time.

## 7. Streamlit state

| Key | Meaning |
|---|---|
| `member_id`, `password_stamp`, `login_at`, `user` | CRM session: account, its password stamp (a new password closes other sessions), login time (12 h), name |
| `customer_id` | Customer opened on the customer page |
| `offer_customer_id`, `bill`, `bill_hash`, `edit`, `saved_customer_id`, `pdf_path`, `offer_no` | Offer page steps |
| `zip` | ZIP of the file prepared on the customer page (customer id, bytes) |
| `notice_*` | Confirmation shown once after a save |

## 8. Errors

| Exception | When | Screen behaviour |
|---|---|---|
| `UnreadableImageError` | Photo is not a readable STEG bill or document | "Reprenez la photo"; manual entry |
| `LLMError` | AI service down, quota reached, invalid answer | "Lecture impossible"; manual entry; document left to the installer; question passed to the team |
| `ValidationError` / `SolarPilotError` | Impossible values for the calculation | Message, no offer or no estimate |
| `ValueError` (upload, accounts) | Wrong type, unreadable content, too big; name already used, short password | Message, nothing saved |

## 9. Tests

`PYTHONPATH=. .venv/Scripts/python -m pytest -q` (193 tests, about 15 seconds)

| File | What it checks |
|---|---|
| `test_calculations.py` | STEG bill, sizing, savings, subsidy and kit sizes, every PROSOL rule has a source, bill amount to kWh, savings range |
| `test_bill_reader.py`, `test_llm.py` | Bill parsing and checks with a fake LLM; image preparation |
| `test_assistant.py` | FAQ search (French and darija); customer space assistant: papers and file questions answered, price / date / complaint questions passed to the team; AI document check with a fake client (signature not seen is noted) |
| `test_crm.py` | Customers, stages, timeline with who did it, today's tasks, messages, documents, team accounts, ZIP, links with the current address, website leads, companies kept apart, upgrade of an old database, PDF, WhatsApp |
| `test_cost.py` | AI answers saved, daily limits, lead sorting, uploads, deletion of old data |
| `test_screens.py` | Every screen runs; login per person; 12-hour session; settings closed to salespeople; new contact; offer; next stage; customer space; document validation and AI refusal overruled; WhatsApp link only once the devis is published, and an unpublished devis never announced in the space; account locked after too many wrong passwords |
| `test_website.py` | Website page (texts escaped, no price); contact → CRM with the same answer for a new or a known number; per-visitor limit; space link request never tells who is a customer; average saving only from 3 real bills; only published reviews, signed with the governorate; images and colours checked |
| `test_demo_data.py` | Demo data: every stage, « Aujourd'hui » filled, the 5 documents in the ZIP, then removed completely |

`tests/conftest.py` gives the tests a temporary storage folder and no AI provider, so a test can never call a real AI service.

Demo data for the presentation: `PYTHONPATH=. .venv/Scripts/python scripts/demo_data.py` (12 fictional clients at every stage, 2 conversations, no AI call); `--remove` deletes them.

## 10. Configuration (`.env`, never published)

| Variable | Use |
|---|---|
| `GEMINI_API_KEY` | Key of the chosen LLM (other providers' keys only for the benchmark) |
| `LLM_PROVIDER`, `LLM_MODEL` | `google`, `gemini-3.5-flash-lite` |
| `PUBLIC_BASE_URL` | Only on a real server (for example `https://crm.example.tn`). Empty on a PC: links use the current Wi-Fi address and the port of `.streamlit/config.toml` |
| `SOLARPILOT_STORAGE` | Storage folder (tests use a temporary one) |
