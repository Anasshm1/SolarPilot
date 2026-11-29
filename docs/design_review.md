# SolarPilot design review

Date: 2026-11-28.

**Status (same day):** done: summary changes 1 to 10, the customer space redesign (step card with dots, papers as chips, message bubbles) and the website copy. Still open: the website design itself (hero, photos, reference style), the darija texts, and the assistant answer wording.

## Scope and method

| Item | Detail |
|---|---|
| What | CRM (Accueil, Clients, Tableau de bord, Fiche client, Devis, Réglages), customer space, website |
| How | Phone screenshots at 400 px wide, demo data, on a copy of the database |
| Measured | Real text colors read from the browser, contrast computed with the WCAG formula, tap target heights |
| Skills used | design-critique, accessibility-review, ux-copy, design-system, design-is (Dieter Rams), Ponytail, Awesome Design MD |

## Summary: the 10 changes that matter most

| # | Change | Where | Effort |
|---|---|---|---|
| 1 | Use the full phone width. Streamlit limits the page to the screen width minus 72 px (`max-width: calc(100vw - 4.5rem)`). Set `max-width: 100%` for phones. | All screens | 1 line of CSS |
| 2 | Active tab text is orange on cream: 2.66:1, below the 4.5:1 minimum. Use dark text with the orange underline. | All tabs | 1 line |
| 3 | Captions (gray small text) are 4.17:1. Use the muted color #6B5B4E (6.17:1). | All screens | 1 line |
| 4 | Customer space and website use another visual language (Streamlit green, blue and red text, yellow box, blue links). Reuse the CRM pieces: cards, chips, step dots. | Customer space, website | Half a day |
| 5 | Refused status in red #FF2B2B is 3.54:1. Use the chip "Refusé" (7.9:1). | Customer space | Part of 4 |
| 6 | Links are default blue #0068C9. Use deep orange #C2410C (4.92:1). | All screens | 1 line |
| 7 | Buttons are 40 px high. Phones need 44 px. | All screens | 1 line |
| 8 | Secondary button border is 1.51:1 on cream: the button edge is hard to see. Use #B08968 (3.01:1). | All screens | 1 line |
| 9 | The customer space repeats the same information 2 or 3 times (progress bar and step list; missing papers in a box, a list and status lines). Keep one of each. | Customer space | Part of 4 |
| 10 | The team table is clipped on phones. Fix 1 gives the room; also shorten "Montant signé" to "Montant". | Tableau de bord | 1 line |

Changes 1, 2, 3, 6, 7, 8 and 10 are small CSS changes in `solarpilot/ui/theme.py`. Changes 4, 5 and 9 are the planned customer space redesign.

---

## 1. Design critique (skill: design-critique)

### Overall impression

The CRM looks serious and calm: cream page, white cards, one orange button per screen. The customer space and the website still look like a plain Streamlit page. They are the parts customers see, so they are the biggest opportunity.

### Usability

| Finding | Severity | Recommendation |
|---|---|---|
| Content is 296 px wide on a 400 px phone. Buttons wrap and tables are clipped. | Critical | Change 1 |
| Reloading the page logs the installer out | Moderate | Known Streamlit limit. Tell the demo team not to pull to refresh. |
| Fiche client: "Télécharger le devis" wraps on 2 lines next to "Nouveau devis", so the pair has two heights | Minor | Label "Télécharger", or fix 1 |
| Customer space: the page is long (3 screens) before the question box | Moderate | Remove repeats (change 9). Put "Une question ?" in a fixed button or near the top. |
| Website: the savings result needs a bill photo first; "Sans photo" is a second tab that is easy to miss | Moderate | Make "Sans photo" a visible text link under the upload: "Pas de facture ? Entrez le montant" |
| Website: the heading "Être appelé gratuitement" and the button repeat the same words | Minor | Heading "Un conseiller vous rappelle", button "Être rappelé" |

### Visual hierarchy

- **What draws the eye first:** CRM: the orange "Faire un devis" or "Passer à…" button. Correct.
- **Customer space:** the eye goes to the orange progress bar, then to the yellow warning box. The current step card is quieter than both. The step should come first.
- **Website:** the company name is the biggest text, and there is no photo. A visitor first needs to see what they get (savings, PROSOL). Lead with that, plus a photo of a real installation.

### Consistency

| Element | Issue | Recommendation |
|---|---|---|
| Status colors | CRM uses chips (green, blue, red, gray). Customer space uses colored text lines. | Same chips everywhere |
| Links | Blue default link in the header and the site | Deep orange #C2410C |
| Progress | CRM uses 7 dots; customer space uses a bar plus a list | Same dots, with the step names under them |
| Headings | CRM uses small bold section titles; customer space and site use large Streamlit subheaders | One heading size for sections |

### What works well

- One main action per screen, in orange, always with dark text (5.62:1).
- Chips always carry a word, so color is never the only signal.
- The Fiche client's step card (step, days, dots, next step) explains the file in one look.
- The dashboard writes every number; nothing depends on color.

---

## 2. Accessibility (skill: accessibility-review, WCAG 2.1 AA)

**Issues found:** 9. Critical: 2. Major: 4. Minor: 3.

### Color contrast (measured)

| Element | Text | Background | Ratio | Needed | Pass |
|---|---|---|---|---|---|
| Body text | #2B2118 | cream #FFF8F0 | 14.95 | 4.5 | Yes |
| Main button text | #2B2118 | orange #F97316 | 5.62 | 4.5 | Yes |
| Muted text in cards | #6B5B4E | white | 6.50 | 4.5 | Yes |
| Chips (neutral, warm, cold) | | | 6.4 to 8.4 | 4.5 | Yes |
| Dashboard bars | #B45309 | cream | 4.77 | 3.0 | Yes |
| Customer space: "done" green | #158237 | cream | 4.66 | 4.5 | Yes, barely |
| Customer space: "checking" blue | #0068C9 | cream | 5.21 | 4.5 | Yes |
| Customer space: warning box text | #926C05 | light yellow | 4.45 | 4.5 | **No** |
| Captions (small gray text) | ink at 60% | cream | 4.17 | 4.5 | **No** |
| Customer space: "refused" red | #FF2B2B | cream | 3.54 | 4.5 | **No** |
| Active tab text | orange #F97316 | cream | 2.66 | 4.5 | **No** |
| Input border | #B08968 | white | 3.17 | 3.0 | Yes |
| Secondary button border | #E3C9AE | cream | 1.51 | 3.0 | **No** |
| Card border | #F0DCC7 | cream | 1.26 | none (decorative) | — |

### Findings

| # | Issue | WCAG | Severity | Recommendation |
|---|---|---|---|---|
| 1 | Active tab text 2.66:1 | 1.4.3 | Critical | Dark text, orange underline |
| 2 | Refused status in red 3.54:1, and it is the one message the customer must act on | 1.4.3 | Critical | Red chip "Refusé" (#991B1B, 7.9:1) |
| 3 | Captions 4.17:1 (hints, dates, the definition notes) | 1.4.3 | Major | Muted #6B5B4E |
| 4 | Warning box text 4.45:1 | 1.4.3 | Major | Dark text in the box, or a card with a chip |
| 5 | Secondary buttons: edge 1.51:1, so "Ouvrir" or "Appeler" barely look like buttons | 1.4.11 | Major | Border #B08968 |
| 6 | Buttons 40 px high; radio buttons and the checkbox are 18 px | 2.5.5 | Major | Buttons 44 px; the labels of radios are clickable, which helps |
| 7 | "Client perdu ?" is a small text link (18 px high) | 2.5.5 | Minor | Keep it small on purpose (rare action), but give it 44 px of tap area |
| 8 | The 7 step dots have a text label for screen readers ("Étape 3 sur 7"), but the customer space bar has none | 1.1.1 | Minor | Same dots with the label |
| 9 | Emoji page icon and check marks "✓" are read aloud as symbols | 1.1.1 | Minor | The chip words already say it; drop the "✓" |

Not tested: keyboard-only use and a real screen reader. Streamlit's own widgets handle focus, but nobody has tried it here.

---

## 3. UX copy (skill: ux-copy)

The words are short and in plain French. A few terms change between screens.

### Consistency of terms

| Thing | Words used today | Use everywhere |
|---|---|---|
| The documents | "Documents" (CRM), "papiers" (customer space), "pièces" (CRM caption) | CRM: "Documents". Customer space: "papiers" is friendlier; keep it, but only there. |
| Last step | "Payé" (CRM), "Terminé" (customer space) | Fine on purpose: the customer does not need "Payé" |
| The customer space | "Espace client", "votre espace", "lien privé" | "Espace client" |

### Recommended copy

| Screen | Today | Recommended | Why |
|---|---|---|---|
| Customer space step note | "Cette étape dépend de : vous" | "À vous de jouer : envoyez vos papiers" | Says who and what, in one line |
| Customer space step note | "Cette étape dépend de : l'installateur" | "C'est à nous : rien à faire pour vous" | Reassures |
| Customer space refused paper | "non accepté, merci d'en envoyer un autre (nette et en entier)" | "À refaire : photo floue ou coupée. Envoyez une photo nette du papier entier." | What happened + how to fix |
| Customer space assistant answer | Repeats the whole step text, then "Votre question est transmise à Sami" | Lead with "Sami vous répond bientôt." and keep one sentence of context | Shorter, more human |
| Website heading | "Être appelé gratuitement" (heading and button) | Heading "Un conseiller vous rappelle"; button "Être rappelé" | No repeat |
| Website ask button | "Demander" | "Poser ma question" | Says what happens |
| Website footer | "Déjà client ? Ouvrez le lien privé reçu sur WhatsApp…" | Keep | Clear |
| CRM Today empty | "Rien d'urgent aujourd'hui." | "Rien d'urgent aujourd'hui. Les nouveaux contacts arrivent ici." | Empty state says what fills it |
| CRM dashboard note | "Les délais « bloqué » sont à confirmer avec les installateurs." | Remove from the screen | An internal note, not for the user |
| Fiche client | "Télécharger le devis" | "Télécharger" (the line above already says "Devis") | Fits the button |

### Localization note

The customer space accepts darija questions, but all fixed texts are French only. A darija or Arabic version of the 7 step texts would help most customers.

---

## 4. Design system (skill: design-system, audit)

**Components reviewed:** 12. **Issues found:** 7. **Score:** 62/100.

### Tokens

| Category | Defined | Hard-coded values found |
|---|---|---|
| Colors | 8 named tokens (INK, MUTED, LINE, CARD, ORANGE, ORANGE_LIGHT, ORANGE_DEEP, DATA) + 8 chip pairs | 24 distinct hex values in `theme.py`; about 10 are written directly in the CSS (#E3C9AE, #B08968, #F7EBDD, #E8D7C6, #D4B9A0, #5B4D42, #9A3412…) |
| Spacing | none | Many ad hoc values (.3rem, .35rem, .45rem, .55rem, .6rem, .65rem, .7rem…) |
| Type sizes | none | 1.85, 1.6, 1.35, 1.25, 1.05, .95, .92, .88, .85, .8, .78, .75 rem: 12 sizes |
| Radius | none | .6rem, .75rem, 999px |

### Components

| Component | Used in CRM | Used in customer space and site | Score |
|---|---|---|---|
| Chip | Yes | No (colored text instead) | 6/10 |
| Card | Yes | Partly (Streamlit border only) | 6/10 |
| Step dots | Yes | No (progress bar) | 5/10 |
| Row with button | Yes | — | 8/10 |
| KPI tile, bars, table | Yes | — | 8/10 |
| Chat bubbles | Yes (CRM messages) | No (plain text in customer space) | 5/10 |
| Main button (dark text on orange) | Yes | Yes | 9/10 |

### Priority actions

1. Use the same chips, cards, step dots and bubbles in the customer space. They already exist in `theme.py`.
2. Name the colors written directly in the CSS (border, line, muted-2), so one change updates every screen.
3. Reduce type sizes to 6: title, section, body, small, chip, number.
4. Use one spacing scale: .25, .5, .75, 1, 1.5 rem.

---

## 5. Dieter Rams audit (skill: design-is)

The three parts were scored separately. One total would hide that the CRM is far ahead of the other two. Scores go from 0 to 3; when unsure, the lower score was kept.

| # | Principle | CRM | Customer space and website | Evidence |
|---|---|---|---|---|
| 1 | Innovative | 2 | 1 | CRM: steps built around the PROSOL file, with who each step depends on. The site follows a common landing page. |
| 2 | Useful | 3 | 2 | CRM: one main button per step. Customer space: the question box is 3 screens down. |
| 3 | Aesthetic | 2 | 1 | CRM: one system, with a blue link and a clipped table. Customer space: 4 color systems (green, blue, red text, yellow box). |
| 4 | Understandable | 2 | 2 | CRM: dots without step names. Customer space: "Cette étape dépend de : vous". |
| 5 | Unobtrusive | 2 | 2 | Quiet chrome; the header takes 2 lines on phones. |
| 6 | Honest | 3 | 3 | Savings are labeled "estimée"; the site gives a range, never a price; the dashboard explains its numbers. |
| 7 | Long-lasting | 2 | 2 | No trends; default Streamlit widgets (number +/-, radio dots) look generic. |
| 8 | Thorough | 2 | 2 | Empty, error, loading and success states exist. Rough edges: margins, clipped table, 40 px buttons. |
| 9 | Resource-light | 0 | 0 | Streamlit loads several MB of JavaScript, and dark mode is ignored on purpose (your decision: light theme only). |
| 10 | As little design as possible | 2 | 1 | Customer space repeats the step (bar + list) and the missing papers (3 times). |
| | **Total (max 30)** | **20** | **16** | |

### Verdict

- **CRM: REFINE.** It reaches 20/30, the threshold for REFINE. The skill's rule also forbids any 0, and the CRM's only 0 is principle 9, which comes from Streamlit and from your light-only decision, not from the screens. The structure is right; polish it with changes 1, 2, 3, 6, 7, 8 and 10.
- **Customer space and website: REDESIGN.** 16/30 is below the threshold. Keep the brand colors, the step texts and the main button. Rebuild the layout with the CRM pieces: step dots with names, one card for "what you must do now", chips for papers, chat bubbles for questions.

The skill ends with a handoff prompt for planning. Here it is, ready for when you say go:

```
/make-plan Redesign the SolarPilot customer space (pages/Client.py) and website (pages/Site.py).
Audit: 16/30. Weak: aesthetic (4 color systems), as little design as possible (repeats).
Preserve: cream #FFF8F0, orange #F97316 with dark text on the main button, step texts in
solarpilot/core/stages.py, chips/cards/step dots/bubbles in solarpilot/ui/theme.py.
Discard: Streamlit colored text for statuses, the progress bar, the yellow warning box, blue links.
Moves: 1) step dots with names + one card "À faire maintenant"; 2) papers as chips, refused in a red
chip with how to fix; 3) questions as chat bubbles, question box near the top; 4) website hero with a
photo and the savings promise, "Sans photo" as a visible link; 5) contrast fixes from the review.
Phone first, 400 px. No dark mode.
```

---

## 6. Ponytail (code view of the design)

| Finding | Recommendation |
|---|---|
| The CSS targets Streamlit's internal names (`stColumn`, `stVerticalBlockBorderWrapper`, `st-key-…`). A Streamlit upgrade can break the layout. | Keep Streamlit pinned at 1.39.0 (it is, in `requirements.txt`). Retest the screenshots before any upgrade. |
| The 10 summary changes are mostly one-line CSS edits in one file | Do them in `theme.py` only; no new files or helpers |

The six code findings from the earlier Ponytail audit are fixed (172 tests pass).

## 7. Awesome Design MD (reference for the website)

84 reference designs are saved in `~/.claude/references/awesome-design-md/design-md/`. For the website, three are close to what SolarPilot needs:

| Reference | What to borrow | Why |
|---|---|---|
| airbnb | Large real photos, rounded cards, warm and simple forms | The site must build trust with families; photos of real installations do that best |
| wise | Big clear numbers, one simple calculator, plain words about money | The savings estimate is the site's main tool |
| claude | Cream background with a warm accent, serif headings, calm spacing | Closest to the chosen cream and orange; shows how a serif title can feel premium |

Borrow principles only. Never copy a brand's logo, name, colors or texts.

## 8. Founder skills

Not used for this review: they test the business (board, competitors, pricing), not the screens. `founder-brand` could later write the brand voice and a tagline for the website.

---

## Not checked

- Real phones (only a 400 px browser), keyboard-only use, and screen readers.
- Desktop width.
- The Devis page after a bill is read (it needs the AI); only its first step was seen.
