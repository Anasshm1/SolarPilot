# SolarPilot – Architecture

## 1. Overview

SolarPilot is the CRM of Tunisian solar installers. It has three connected parts:

| Part | For whom | Role |
|---|---|---|
| Website (public) | Visitors | Build trust and capture contacts: who the installer is, how they work, published reviews, numbers measured in the CRM. Never a price |
| CRM (private) | Responsable and salespeople, each with their own account | Follow every customer from the first contact to the end of the PROSOL file |
| Customer space (private link) | Customers | See the file progress, send documents, ask questions |

Principle: **the website attracts, the CRM decides, the customer space reassures.**

Technologies: Python, Streamlit (screens), SQLite (database), a vision LLM through an API (Gemini 3.5 Flash-Lite, free tier for the demo), WhatsApp through free `wa.me` links.

## 2. Layers

```
┌──────────────────────────────────────────────────────────────────┐
│  SCREENS (Streamlit)                                             │
│  CRM: Home · Customer · Offer · Settings (team login)            │
│  Public: Website (website/, port 8600) · Customer space (Client) │
└───────────────────────────────┬──────────────────────────────────┘
                                │ calls functions
┌───────────────────────────────▼──────────────────────────────────┐
│  LOGIC (solarpilot/ package)                                     │
│  core:   stages · documents · leads · usage · sizing · finance · │
│          offer                                                   │
│  ai:     bill_reader · paperwork · rag · agent                   │
│  output: offer_pdf · whatsapp                                    │
└───────────────────────────────┬──────────────────────────────────┘
                                │ reads / writes
┌───────────────────────────────▼──────────────────────────────────┐
│  DATA & SERVICES                                                 │
│  db/repositories → SQLite · data/*.json · storage/ (files)       │
│  llm/client → one LLM API (document answers cached)              │
└──────────────────────────────────────────────────────────────────┘
```

**Rules**
- Screens contain no calculation, no SQL and never call the LLM directly.
- Every LLM call goes through `llm/client.py`. Changing the AI provider changes one setting.
- Business values (tariffs, PROSOL rules, prices, stages, documents) are in data files or one module, not spread in the code.
- Rules decide first; the AI helps where rules cannot. The installer always has the last word.
- One database for all installer companies: every record has a `company_id`.

## 3. Screens

| Screen | File | What it does |
|---|---|---|
| Home | `app.py` | "Faire une offre", "Ajouter un client", **Aujourd'hui** (questions waiting, hot contacts, actions due, follow-ups), customer list with filters ("Seulement mes clients" for a salesperson), link to the website |
| Customer | `pages/Customer.py` | Stage and "Passer à …", WhatsApp message for the stage, next action with a date, tabs: Offre · Documents (official list, review, ZIP of the whole file) · Messages · Historique (who did what) · Infos |
| Offer | `pages/Offer.py` | Bill photo → read by AI → offer (savings, payback, size, PROSOL kit) → name and phone → PDF and WhatsApp. Works for a new customer or an existing contact |
| Settings ("Réglages") | `pages/Settings.py` | Responsable, 4 tabs: Mon entreprise (company, logo, prices, AI document check, deletion of old documents), Mon site (texts, photos), Mon équipe (accounts), Mon compte. A salesperson sees only "Mon compte" |
| Website | `solarpilot/website/server.py` + `site.html` (port 8600, or `/?c=<slug>`) | Separate site, same database. Who we are, how we work, services, photos, zone, published reviews, numbers measured in the CRM; form (name, phone, city) → new CRM contact; "Espace client" → the team sends the link again on WhatsApp; WhatsApp button. Never a price |
| Customer space | `pages/Client.py?t=<token>` | Progress with "who it depends on", missing documents with help and upload (optional AI check), offer and PDF, questions answered by the assistant, advisor on WhatsApp |

The page menu is hidden. CRM screens ask each person for their name and password, and open each other with buttons. The website is public. The customer space opens only with its private link.

## 4. Customer stages

Contact → Offre envoyée → Signé → Dossier complet → Déposé à la STEG → Installé → Payé, plus Perdu (with a reason).

Each stage (`core/stages.py`) has: a label, a text for the customer, who it depends on (customer, installer, STEG) and an optional WhatsApp message. To confirm with installers.

## 5. Main flows

**Website contact to customer**
```
Visitor → who the installer is, how they work, reviews and numbers measured in the CRM
   → name, phone, city, consent → new contact in the CRM (source "Site web")
   → "Nouveau contact : appeler" in "Aujourd'hui". A known phone number adds a line, not a duplicate.
   → the same answer for a new or a known number: the team sends the space link on WhatsApp
```

**Offer**
```
Bill photo → bill_reader (AI, cached) → check_bill (flags doubtful values; an estimated bill gets a warning)
   → usage (12 months) → sizing (2–3 sizes) → finance (price, subsidy, savings, payback)
   → offer_pdf; once the installer publishes it in the customer space, the WhatsApp message carries the link
   → stage "Offre envoyée", timeline updated
```

**File**
```
Stage "Signé" → WhatsApp message asks for documents → customer sends them in the space
   → AI check (optional): unreadable, wrong document, cut or unsigned → refused at once,
     with the reason; otherwise "to check" with what the AI saw (no signature seen: "signature à vérifier")
   → installer validates or refuses (can overrule the AI)
   → 5 official documents valid → "Dossier complet" → ZIP of the whole file → "Déposé à la STEG" → ...
Each step: one tap, one prepared WhatsApp message, one line in the timeline (with who did it).
```

**Questions (customer space, French or darija)**
```
Question → rules: price, negotiation, complaint, date → passed to the installer's team
   → "where is my file?" → answered from the stage and the missing documents
   → papers questions in the FAQ (data/docs/prosol_faq.md, keyword search) → answer, no AI
   → everything else → passed to the team, no automatic answer
Every answer in the customer space is saved; the installer sees the whole conversation.
```

## 6. Database (SQLite)

| Table | Content |
|---|---|
| `company` | Installer company, settings (JSON), website address (slug) |
| `team_member` | Team accounts: name, role (responsable or commercial), password hash, active |
| `customer` | Contact details, stage and date, private link token, salesperson, source, hot/warm/cold, next action |
| `offer` | Bill values, 12-month usage, system, price, subsidy, savings, payback, PDF path |
| `document` | PROSOL documents: type, file, status (valid, to check, refused), notes of the AI check, sent by customer or installer |
| `message` | Conversation: customer, assistant, installer; flag "waiting for the installer" |
| `activity` | Timeline of everything that happens to a customer, with who did it (internal) |
| `quota_usage` | Daily counters for the limits on public pages |

Every table except `quota_usage` has `company_id`. Old databases are upgraded automatically (`db/connection.py`).

## 7. PROSOL rules and sources

| Item | Where | Status |
|---|---|---|
| Eligibility (1,200 to 1,800 kWh a year, meter in the applicant's name), kit sizes, file documents, fees, delays, bidirectional meter | `data/prosol.json`, `core/documents.py` | Checked in the STEG manual of procedures, PROSOL ELEC Économique, October 2025 |
| Subsidy amount, loan rate and length, classic and social programs, batteries | `data/prosol.json` | From the press: "à confirmer" |
| Credit for surplus energy on later bills | FAQ | Not found: "à confirmer" |
| Tariffs: energy price, fixed fee, taxes | `data/tariffs.json` | Energy price and fixed fee match a 2026 bill. The same bill shows VAT 7% and FTE 0.005 DT/kWh (file: 13% and 0.001): to confirm before changing |

Every rule in `data/prosol.json` has its source, link, status and date checked; a test fails if one is missing. The rules still to confirm are asked in the installer interviews (questions P1–P7 of `docs/interviews/guide.md`).

## 8. Cost and data choices

| Choice | Why |
|---|---|
| One app and one database for all companies | One server, one update for everyone |
| Rules before AI (lead sorting, document refusals), FAQ before AI (assistant) | Most decisions cost nothing |
| AI answers on documents saved by file hash (`llm/cache.py`) | The same document is never paid twice |
| Daily limits on public pages (per visitor and per website) and AI features (`DAILY_LIMITS`) | Bots cannot run up the AI bill or use up the day for real visitors |
| Images resized before sending; PDFs sent as they are | Fewer tokens per request |
| WhatsApp through `wa.me` links, private links instead of SMS codes | No cost per message |
| The website asks only name, phone and city, with consent, and never shows the space link | No personal data without consent; typing someone else's number gives nothing |
| AI document check off by default | With the free tier, Google may use the data: demo with specimen documents only |
| Live checks on the free tier | Bill copies with the name, address or phone covered; fake documents |
| Demo data (`scripts/demo_data.py`) | Fictional clients, fake numbers starting with 00, specimen documents; `--remove` deletes them and only them |
| Documents of finished files deleted after a retention time | Less personal data kept, less storage |
| Real bills never published (`data/samples/` in `.gitignore`) | They contain names and addresses |

## 9. Error handling

| Problem | Behaviour |
|---|---|
| Blurry photo or not a STEG bill | Message to retake the photo; manual entry always possible (the bill amount, in the CRM or the customer space) |
| AI service down or daily quota reached | Message; manual entry; documents left to the installer; questions passed to the team |
| Doubtful value on the bill | Warning "Vérifiez la consommation"; values editable |
| Document refused by the AI check | The customer sees the reason and sends another; the installer can validate it anyway |
| Unknown or wrong customer space link | "Lien non valide", no data shown |
| Wrong file type or too big | Clear message, nothing saved |
| The PC changed network (new Wi-Fi address) | Links use the current address, found each time a link is made (`network.py`) |
