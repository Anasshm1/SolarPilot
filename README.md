# SolarPilot

SolarPilot is a CRM for solar installers. It has three connected parts: the website brings in contacts, the CRM follows each customer, and the customer space keeps the customer informed.

ENISo IA2 microproject, 2026. The interface is in French.

![The day's tasks: who to call, who to answer](docs/screenshots/today.png)

*All names and numbers in the screenshots are fictional.*

## Where the AI is, and where it is not

| Task | How |
|---|---|
| Reading an electricity bill, checking a document | Vision LLM with a fixed JSON format |
| Prices, savings, lead score, next step | Plain code, so the result can be explained and tested |
| Answering a customer | Rules and a FAQ, no AI. Prices, complaints and everything else go to a person |

**How I check the bill reader:** `benchmarks/llm_study.py` gives the same bills to each model and compares the answers with values typed by hand. The rule was written before the test: every consumption correct, at least 90% of fields, no errors, 15 s or less, then the cheapest.

First result (24 November 2026): Gemini 3.5 Flash-Lite read 97% of the fields, for about $0.89 per 1,000 bills. **This is a very small test: 6 readings of 3 bills.** The second model could not be compared because its free quota ran out, and an earlier run failed when the service was overloaded. More bills and more models are the next step.

![Dashboard: where every customer stands](docs/screenshots/dashboard.png)

## Website

| Question | Answer |
|---|---|
| Who uses it | Visitors: people who might install solar panels. |
| What it does | Presents the installer: who they are, how they work, services, photos, zone, client reviews and numbers measured in the CRM (installations, average saving per month from at least 3 real bills). It never shows a price or a devis. |
| How | The visitor leaves name, phone and city: a new contact appears in the CRM. "Espace client" asks for the phone; if it is known, the team gets a request to send the private link again on WhatsApp. |
| Settings | Colours, texts, services, steps, zone, years and photos in Réglages → Site. The logo is in Réglages → Entreprise. Reviews come from the customer space and appear only after the installer publishes them. |

Separate site served next to the CRM, same database: `solarpilot/website/server.py` (page `site.html`, API `/api/site`, `/api/leads`, `/api/space-link`).

## CRM

| Question | Answer |
|---|---|
| Who uses it | The installer's team. The responsable sees everything. A salesperson sees their own customers first ("Mes clients" filter, personal numbers); the day's tasks and the full client list are shared by the team. |
| What it does | Follows every customer from first contact to payment, in 7 steps, plus "Perdu". |
| How | See the screens below. |

| Screen | File (in `web/src/`) | What it does |
|---|---|---|
| Connexion | `pages/Login.jsx` | Sign-in card: account, password; first use creates the owner account. |
| Aujourd'hui (home) | `pages/Today.jsx` | 4 numbers (devis waiting, blocked files, signed, reminders), the day's tasks, the agenda. |
| Clients | `pages/Customers.jsx` | Search and filters (kept when you open a client and come back). |
| Tableau de bord | `pages/Dashboard.jsx` | Overview tab and details tab. |
| Navigation | `Layout.jsx` | Sidebar on a PC, bar at the bottom on a phone; PC screens use the full width. |
| Fiche client | `pages/Customer.jsx` | The step and one main button. Call or send a WhatsApp in one tap. Documents, messages, history and details. |
| Devis | `pages/NewOffer.jsx` | Makes a devis in 3 steps: Facture → Devis → Envoi. |
| Réglages | `pages/Settings.jsx` | Company, website texts, team and account. |

Every screen asks `solarpilot/api.py` (FastAPI) for its data and sends every change there as JSON (files: a form with
the `X-SolarPilot` header). The screens hold no business rule: the API checks the session and calls `solarpilot/`.

The 7 steps: Contact → Devis envoyé → Signé → Dossier complet → Déposé à la STEG → Installé → Payé.

## Customer space

| Question | Answer |
|---|---|
| Who uses it | The customer, through a private link sent on WhatsApp, then a 4-digit code (the end of their phone number). No password. |
| What it does | Shows where the file stands, and what the customer is waiting for or must still send. |
| How | The customer sees the steps of their file and the documents still missing. They send a photo or PDF, and the AI checks it. They can download their devis and ask questions: the assistant answers simple ones, and the rest go to the installer. |

Screen: `web/src/pages/Space.jsx` (address `/Client?t=<link>`, the same as the links already sent).

## How the three parts connect

1. **Website → CRM:** a visitor leaves a contact, and it lands in the CRM as a new contact to call.
2. **CRM → customer space:** each step change prepares a WhatsApp message with the private link.
3. **Customer space → CRM:** documents and questions come back to the installer, under "À vérifier" or "À répondre".

## Run it

```
cd web; npm install; npm run build; cd ..        # once, and after each change of the screens
.venv/Scripts/python -m scripts.start
```

This starts the CRM (port 8502) and the website (port 8600) together; Ctrl+C stops both. Phones on the same Wi-Fi can open the website and the customer space. To start only one: `.venv/Scripts/python -m uvicorn solarpilot.api:app --host 0.0.0.0 --port 8502` (CRM) or `.venv/Scripts/python -m solarpilot.website.server` (website). While changing the screens: `cd web; npm run dev` (port 5173, it sends `/api` to the server on 8502).

- HTTPS: set `SOLARPILOT_SSL_CERT` and `SOLARPILOT_SSL_KEY` (PEM files) before `scripts.start`; both servers then refuse plain HTTP and the links use https.
- Backup: `.venv/Scripts/python -m scripts.backup <folder>` makes a dated ZIP (database + files) and keeps the last 14. Daily schedule: see `scripts/backup.py`.
- Demo data (13 fictional customers): `PYTHONPATH=. .venv/Scripts/python scripts/demo_data.py`. To remove it, add `--remove`.
- Tests: `PYTHONPATH=. .venv/Scripts/python -m pytest -q` (the API is tested in `tests/test_api.py`)
- Data folder: `SOLARPILOT_STORAGE` (default `storage/`). Port: `SOLARPILOT_PORT` (default 8502).

## Stack

React 18 (Vite) for the screens, FastAPI for the API, Tornado for the website, SQLite, and pytest. Bills and documents are read by Gemini (free tier), so use only fictional or masked documents. The business logic is in `solarpilot/`, kept separate from the screens in `web/`.

More detail: `docs/explication_code_v2.pdf` (architecture, role of every file, API, security).
