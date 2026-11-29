# SolarPilot: product audit and website plan

Date: 2026-11-28 (evening). Report only: no code changed for this audit.
Evidence: phone (400 px) and PC (1366 px) screenshots of every screen, on a copy of the database with demo data; 177 tests passing.

## 1. Where the product stands

| Part | Who uses it | State | Rams score (out of 30) | Verdict |
|---|---|---|---|---|
| CRM | Owner, salespeople | Navigation, full width on PC, one-tap tasks, calendar, login page | about 24 (was 20) | Polish only |
| Customer space | Customers with a devis or signed | Step card, papers as chips, chat bubbles | about 21 (was 16) | Polish only |
| Website | Visitors | Wording and contrast fixed; layout still a plain Streamlit page | about 14 | Rebuild (section 4) |

The CRM and the customer space are ready to show. The website is now the weakest part, and it is the first thing a new customer sees.

## 2. Findings, whole product

### Must fix before the demo

| # | Finding | Where | Fix |
|---|---|---|---|
| 1 | The project is not in git. One wrong edit, and there is no way back except a manual backup. | Whole project | `git init` and a first commit (5 min) |
| 2 | On PC, the company name on the website is off-center: the title sits in a column next to an empty logo space. | Website header | Part of the website rebuild; or a one-line fix |
| 3 | Reloading the page logs the installer out (Streamlit keeps the login in the open tab only). | CRM | For the demo: never pull to refresh. Real fix in section 5. |
| 4 | The CRM and the website run on this PC, reachable only on the same Wi-Fi. The jury cannot open them from their own phones on mobile data. | Hosting | Decide: same-Wi-Fi demo, or a public link (only if you ask for it) |

### Should fix (simplicity and polish)

| # | Finding | Where | Fix | Effort |
|---|---|---|---|---|
| 5 | Stage filter is a dropdown; chips with counts would be one tap and show the pipeline | Clients | Batch C item 4 | 1 h |
| 6 | A document to check appears twice (list, then a big card lower down) | Fiche client | Batch C item 5 | 1.5 h |
| 7 | Home numbers cannot be tapped | Aujourd'hui | Batch C item 9 | 1 h |
| 8 | The assistant's answer in the customer space repeats the whole step text before saying the advisor will reply | Customer space | Shorter answer: "Sami vous répond bientôt" + one sentence | 30 min |
| 9 | All fixed texts are French only; many customers would read darija or Arabic more easily | Customer space | Translate the 7 step texts and the paper hints | 2 h + review by a native speaker |
| 10 | Price fields have "– +" buttons nobody uses | Réglages | Hide the steppers | 15 min |

### Working well (keep)

- One main action per screen, in orange with dark text.
- Every status has a word, never color alone; contrast and tap sizes pass on all CRM screens.
- The task row does the task: Appeler, Relancer, Répondre, and "Fait" plans the next reminder.
- After a step change, the CRM offers the WhatsApp message to the client.
- The customer space says who must act ("À vous de jouer", "C'est à nous").
- Text typed by customers and visitors is always shown as text (tested).
- A phone number already known does not create a duplicate client (tested in `create_lead`).

## 3. The website today, as a visitor sees it

| Question a visitor asks | Today's answer |
|---|---|
| Who are you? | A name and two sentences. No photo, no logo, no proof (installations, years, PROSOL approval). |
| What do I gain? | The savings tool is in the middle, behind two tabs; "Sans photo" is easy to miss. |
| Can I trust you? | Nothing on the page shows real work or real customers. |
| How do I contact you? | A long form with 3 questions and a long consent sentence. The WhatsApp button only shows if the phone is set. |
| Is it fast? | Streamlit loads several MB of JavaScript before showing anything: slow on mobile data. |
| Can Google find it? | No. Streamlit builds the page in the browser; search engines see an almost empty page. |

The first four are design problems. The last two cannot be fixed inside Streamlit: they are why section 4 recommends a real website.

## 4. How to make a professional website connected to the CRM

### Recommended architecture

```
 Visitor's phone
      |
      v
 WEBSITE (static: HTML + CSS + a little JavaScript)       fast, found by Google, looks professional
      |  1. GET  /api/site/<company>     texts, photos, zone (from CRM Réglages > Site)
      |  2. POST /api/estimate           bill amount (or photo) -> savings RANGE, never a price
      |  3. POST /api/leads              name, phone, 3 answers, consent, bill photo
      |  4. POST /api/question           general PROSOL question -> assistant answer
      v
 LEADS API (FastAPI, Python, about 150 lines)             same solarpilot package as the CRM
      |  reuses: create_lead (sorting + no duplicates), savings_range, read_bill,
      |          agent.answer, use_quota (daily limits), save_upload, add_note
      v
 SQLite database (already in WAL mode: CRM and API can share it)
      |
      v
 CRM "Aujourd'hui"  ->  new contact, sorted Chaud / Tiède / Froid, bill attached, estimate in the timeline
```

The website never sees prices, other clients or the CRM. It can only do the 4 things above. The CRM stays private.

### Why this and not the alternatives

| Option | For | Against | Verdict |
|---|---|---|---|
| A. Keep the Streamlit page, restyle it | Quickest; nothing new to run | Still slow, still invisible to Google, still looks like a tool; the website and the CRM share one server | Fine for the school demo only |
| B. Static website + small leads API (recommended) | Fast, found by Google, full design freedom, the CRM stays private, the same SQLite and code | One more small program to run (the API) | Professional and still simple |
| C. WordPress or Wix + a form that calls the API | Installers know these tools | Another system to maintain; the product promise "a website without a web designer" is lost | No |

### The website's sections (phone first)

| # | Section | Content | Comes from |
|---|---|---|---|
| 1 | Header | Logo, phone, WhatsApp button, "Espace client" link | Réglages > Entreprise |
| 2 | Hero | One promise ("Vos panneaux solaires et votre dossier PROSOL, sans souci"), a real installation photo, two buttons: "Estimer mes économies" and "Être rappelé" | Réglages > Site |
| 3 | Proof band | Number of installations done, zone, "Dossier PROSOL géré pour vous" | Counted from the CRM (clients at "Installé" or "Payé") |
| 4 | Savings tool | One field (bill amount) with "ou envoyez une photo de la facture" as a link; result: a range + "un conseiller vous fait un devis gratuit" | API /estimate |
| 5 | How it works | The 4 steps, with icons | Fixed text |
| 6 | Installations | 3 to 6 photos | Réglages > Site photos |
| 7 | Questions | 5 PROSOL questions (who can get the kit, how long, what papers) + the question box | FAQ file + API /question |
| 8 | Contact | Name, phone; the 3 questions as one-tap chips; a short consent line with a link to the details | API /leads |
| 9 | Footer | Address, zone, "Vos données" (what is kept and for how long) | Réglages |

Design: same tokens as the CRM (cream #FFF8F0, solar orange with dark text, deep orange links), one serif or strong heading font, large real photos. Borrow principles from the references already saved: Airbnb (real photos, warm cards) and Wise (one big clear number).

### The professional details of the connection

| Detail | Why | How |
|---|---|---|
| No duplicate clients | A visitor may send the form twice | Already done: `create_lead` adds a timeline line when the phone exists |
| Know where leads come from | To see which channel works (Facebook, Google, flyer) | The site passes `?utm_source=facebook`; the API stores "Site web · Facebook" as the source; the dashboard already groups by source |
| Spam protection | Public forms attract bots | Hidden honeypot field, daily limits (already `use_quota`), phone format check |
| Consent kept as proof | Personal data law | Store "consent given" with date and the text shown |
| Only the website can call the API | Nobody else posts fake leads | CORS limited to the website's address; size limits on uploads (already 10 MB) |
| Thank-you step | The visitor must know it worked | "Merci, Sami vous appelle aujourd'hui" + WhatsApp button |
| The installer sees it at once | A hot lead goes cold in hours | It lands first in "Aujourd'hui" (already); optional: a WhatsApp alert to the owner |
| One website per installer | SolarPilot sells to many installers | The address carries the company (`/site/soleil-demo`), like `?c=<slug>` today |

### Hosting (when you decide to go public)

| Piece | Where | Cost |
|---|---|---|
| Website (static files) | Netlify, Vercel or GitHub Pages | Free tier |
| Leads API + CRM | One small server (or a PC with a tunnel for the demo) | Free tier or small monthly fee |
| Domain | `soleil-demo.tn` or a subdomain | Optional for the demo |

Nothing goes public until you explicitly ask.

## 5. Plan and timing

| Step | Work | Time | When |
|---|---|---|---|
| 0 | `git init` + first commit | 5 min | Now |
| 1 | Leads API (FastAPI): the 4 endpoints, reusing the existing functions; tests | 2 to 3 h | Before the website |
| 2 | Static website: the 9 sections, phone first, connected to the API | 3 to 4 h | After step 1 |
| 3 | Check the full journey: site form, then CRM "Aujourd'hui", then devis, then customer space | 30 min | After step 2 |
| 4 | Later (after Dec 1): persistent login (cookie), a real server, a domain | — | Production |

With the deadline on Tue Dec 1 and the report, slides and video still to do:

- **If time is short:** keep the Streamlit website for the demo (option A, with a hero, photos and the shorter form: about 2 h), and present option B as the production architecture in the report, with the diagram above.
- **If you have one more day:** build option B (steps 1 to 3, about 6 to 7 h). It is a strong point for the jury: a real website feeding a real CRM.

## Not checked

- Real phones, keyboard-only use, screen readers.
- The Devis screen after a bill is read (needs the AI).
- Load: tested for one installer and a few visitors, not hundreds of visitors at once.
