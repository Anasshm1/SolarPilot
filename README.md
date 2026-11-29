# SolarPilot

SolarPilot is a CRM for solar installers. It has three connected parts: the website brings in contacts, the CRM follows each customer, and the customer space keeps the customer informed.

ENISo IA2 microproject, 2026.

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

| Screen | File | What it does |
|---|---|---|
| Connexion | `solarpilot/ui/state.py` | Sign-in card: account, password; first use creates the owner account. |
| Aujourd'hui (home) | `app.py` | 4 numbers (to do, devis waiting, blocked files, signed), then the day's tasks. |
| Clients | `pages/Customer_list.py` | Search and filters (kept when you open a client and come back). |
| Tableau de bord | `pages/Dashboard.py` | Overview tab and details tab. |
| Navigation | `solarpilot/ui/components.py` | Sidebar on a PC, bar at the bottom on a phone; PC screens use the full width. |
| Fiche client | `pages/Customer.py` | The step and one main button. Call or send a WhatsApp in one tap. Documents, messages, history and details. |
| Devis | `pages/Offer.py` | Makes a devis in 3 steps: Facture → Devis → Envoi. |
| Réglages | `pages/Settings.py` | Company, website texts, team and account. |

The 7 steps: Contact → Devis envoyé → Signé → Dossier complet → Déposé à la STEG → Installé → Payé.

## Customer space

| Question | Answer |
|---|---|
| Who uses it | The customer, through a private link sent on WhatsApp. No password. |
| What it does | Shows where the file stands, and what the customer is waiting for or must still send. |
| How | The customer sees the steps of their file and the documents still missing. They send a photo or PDF, and the AI checks it. They can download their devis and ask questions: the assistant answers simple ones, and the rest go to the installer. |

Screen: `pages/Client.py`

## How the three parts connect

1. **Website → CRM:** a visitor leaves a contact, and it lands in the CRM as a new contact to call.
2. **CRM → customer space:** each step change prepares a WhatsApp message with the private link.
3. **Customer space → CRM:** documents and questions come back to the installer, under "À vérifier" or "À répondre".

## Run it

```
.venv/Scripts/python -m scripts.start
```

This starts the CRM (port 8502) and the website (port 8600) together; Ctrl+C stops both. Phones on the same Wi-Fi can open the website and the customer space. To start only one: `.venv/Scripts/streamlit run app.py --server.address 0.0.0.0` (CRM) or `.venv/Scripts/python -m solarpilot.website.server` (website).

- Demo data (13 fictional customers): `python scripts/demo_data.py`. To remove it, add `--remove`.
- Tests: `PYTHONPATH=. .venv/Scripts/python -m pytest -q`

## Stack

Python 3.11, Streamlit, SQLite and pytest. Bills and documents are read by Gemini (free tier), so use only fictional or masked documents. The business logic is in `solarpilot/`, kept separate from the screens in `pages/`.

More detail: `docs/architecture.md` and `docs/code_architecture.md`.
