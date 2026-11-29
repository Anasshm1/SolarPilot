"""Look of the app: the light theme (cream and solar orange) and small HTML pieces.

Colors (decided with the user on 2026-11-27): page cream, cards and fields white, very light
orange for highlights, solar orange only for the main action (dark text on it), deep orange
for links. Statuses are never orange: green done, blue in progress or to check, red refused,
gray not started. Every label shows its word, so color is never the only signal.
The base colors are in .streamlit/config.toml; this file adds what the theme cannot set.

Any text typed by a person (customer, visitor, team) goes through esc() before it is put
in HTML.
"""
import html
import re

import streamlit as st

INK, MUTED, LINE, CARD = "#2B2118", "#6B5B4E", "#F0DCC7", "#FFFFFF"
ORANGE, ORANGE_LIGHT, ORANGE_DEEP = "#F97316", "#FFEDD5", "#C2410C"
DATA = "#B45309"   # dashboard bars: one series, checked for lightness, chroma and contrast on white

# kind -> (background, text)
CHIPS = {
    "ok": ("#DCFCE7", "#166534"),         # done, valid
    "info": ("#DBEAFE", "#1E40AF"),       # in progress, to check
    "bad": ("#FEE2E2", "#991B1B"),        # refused, late, lost
    "neutral": ("#F3EEE8", "#5B4D42"),    # not started, stage
    "hot": (ORANGE, INK),
    "warm": (ORANGE_LIGHT, "#9A3412"),
    "cold": ("#E2E8F0", "#334155"),
    "action": (ORANGE_LIGHT, "#9A3412"),  # something to do now (a question to answer)
}

_CHECK = ('<svg width="11" height="11" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3.5" '
          'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><polyline points="20 6 9 17 4 12">'
          '</polyline></svg>')

# The SolarPilot mark: a sun, solar orange with dark rays (decorative, the name is written next to it).
LOGO = ('<svg width="44" height="44" viewBox="0 0 44 44" aria-hidden="true"><rect width="44" height="44" rx="12" '
        f'fill="{ORANGE}"/><circle cx="22" cy="22" r="7" fill="{INK}"/><g stroke="{INK}" stroke-width="2.6" '
        'stroke-linecap="round"><line x1="22" y1="7" x2="22" y2="10.5"/><line x1="22" y1="33.5" x2="22" y2="37"/>'
        '<line x1="7" y1="22" x2="10.5" y2="22"/><line x1="33.5" y1="22" x2="37" y2="22"/>'
        '<line x1="11.4" y1="11.4" x2="13.9" y2="13.9"/><line x1="30.1" y1="30.1" x2="32.6" y2="32.6"/>'
        '<line x1="11.4" y1="32.6" x2="13.9" y2="30.1"/><line x1="30.1" y1="13.9" x2="32.6" y2="11.4"/></g></svg>')

BASE_CSS = f"""
[data-testid="stDecoration"] {{ display: none; }}
header[data-testid="stHeader"] {{ background: transparent; height: 2.5rem; }}
[data-testid="stElementContainer"]:has(style) {{ display: none; }}
[data-testid="stMainBlockContainer"], .block-container {{ padding-top: 2.75rem; padding-bottom: 3rem; }}
@media (max-width: 640px) {{
  [data-testid="stMainBlockContainer"], .block-container {{ padding-left: 1rem; padding-right: 1rem;
    max-width: 100% !important; }}   /* Streamlit keeps 72 px free on phones: use the full width */
}}
h1 {{ font-size: 1.85rem !important; padding-top: .2rem !important; }}
h3 {{ font-size: 1.25rem !important; }}
button[kind="primary"], button[kind="primaryFormSubmit"], a[kind="primary"],
[data-testid^="stBaseButton-primary"], [data-testid^="stBaseLinkButton-primary"] {{
  color: {INK} !important; font-weight: 600; }}
button[kind="primary"] *, button[kind="primaryFormSubmit"] *, a[kind="primary"] * {{ color: {INK} !important; }}
button[kind="secondary"], button[kind="secondaryFormSubmit"], a[kind="secondary"] {{
  background: {CARD}; border-color: #B08968; }}   /* 3:1 on cream: the button edge is visible */
button[kind], a[kind] {{ min-height: 44px; }}      /* phone tap size */
[data-baseweb="input"], [data-baseweb="textarea"], [data-baseweb="select"] > div:first-child {{
  border: 1px solid #B08968 !important; }}
[data-baseweb="input"]:focus-within, [data-baseweb="textarea"]:focus-within,
[data-baseweb="select"] > div:first-child:focus-within {{ border-color: {ORANGE} !important; }}
[data-testid="stForm"] {{ background: {CARD}; border-color: {LINE}; border-radius: .75rem; }}
[data-testid="stExpander"] details {{ background: {CARD}; border-color: {LINE}; border-radius: .75rem; }}
[data-testid="stFileUploaderDropzone"] {{ background: {CARD}; border: 1px dashed #B08968; }}
[data-testid="stFileUploaderDropzoneInstructions"] > div:last-child > span,
[data-testid="stFileUploaderDropzoneInstructions"] > div:last-child > small {{ display: none; }}
[data-testid="stFileUploaderDropzoneInstructions"] > div:last-child::before {{ content: "Glissez le fichier ici"; }}
[data-testid="stFileUploaderDropzoneInstructions"] > div:last-child::after {{
  content: "10 Mo maximum"; display: block; font-size: .8rem; color: {MUTED}; }}
.st-key-roof_box [data-testid="stFileUploaderDropzoneInstructions"] > div:last-child::after {{
  content: "25 Mo maximum (photo 360°)"; }}
@media (max-width: 640px) {{
  [data-testid="stFileUploaderDropzoneInstructions"] > div:last-child::before {{ content: "Photo ou fichier"; }}
}}
[data-testid="stFileUploaderDropzone"] button {{ font-size: 0 !important; }}
[data-testid="stFileUploaderDropzone"] button::after {{ content: "Choisir un fichier"; font-size: 1rem; }}
[data-baseweb="tab-list"] {{ gap: .85rem; }}
[data-baseweb="tab"] {{ min-height: 44px; }}
[data-baseweb="tab"] p {{ font-size: .95rem; }}
[data-baseweb="tab"][aria-selected="true"], [data-baseweb="tab"][aria-selected="true"] * {{ color: {INK} !important; }}
[data-testid="stCaptionContainer"] {{ color: {MUTED}; }}
[data-testid="stMarkdownContainer"] a:not([kind]), [data-testid="stCaptionContainer"] a:not([kind]) {{
  color: {ORANGE_DEEP}; }}
[data-testid="stCaptionContainer"] a:not([kind]) {{ display: inline-block; padding: .8rem 0; margin: -.8rem 0; }}   /* 44 px tap area, same line height */
[data-testid="stMetricValue"] {{ font-size: 1.6rem; }}
[data-testid="stMetricLabel"] p {{ color: {MUTED}; }}
.sp-chip {{ display: inline-block; padding: .05rem .5rem; border-radius: 999px; font-size: .78rem;
  font-weight: 700; line-height: 1.5; white-space: nowrap; vertical-align: middle; }}
.sp-muted {{ color: {MUTED}; font-size: .88rem; }}
.st-key-login_box {{ width: 100%; max-width: 410px; margin: 6vh auto 0; }}
.st-key-login_box [data-testid="stElementContainer"], .st-key-login_box [data-testid="stElementContainer"] > * {{
  width: 100% !important; max-width: 100%; }}   /* Streamlit sets a pixel width on each element */
.sp-login-head {{ display: flex; align-items: center; gap: .75rem; margin-bottom: 1.6rem; }}
.sp-login-name {{ font-size: 1.3rem; font-weight: 700; line-height: 1.15; }}
.sp-login-title {{ font-size: 1.7rem; font-weight: 700; line-height: 1.2; }}
.sp-login-foot {{ text-align: center; color: {MUTED}; font-size: .8rem; margin-top: .6rem; }}
.sp-brand {{ font-size: 1.35rem; font-weight: 700; line-height: 1.2; }}
.sp-row-title {{ display: flex; flex-wrap: wrap; align-items: center; gap: .3rem .4rem; font-weight: 700; }}
.sp-section {{ font-size: 1.05rem; font-weight: 700; margin: .9rem 0 .35rem; }}
.sp-steps {{ display: flex; align-items: center; margin: .45rem 0 .1rem; }}
.sp-dot {{ width: 18px; height: 18px; flex: 0 0 auto; box-sizing: border-box; border-radius: 999px;
  display: flex; align-items: center; justify-content: center; }}
.sp-dot.done {{ background: {ORANGE}; color: {INK}; }}
.sp-dot.now {{ width: 22px; height: 22px; background: {CARD}; border: 4px solid {ORANGE}; }}
.sp-dot.next {{ background: {CARD}; border: 2px solid #D4B9A0; }}
.sp-link {{ height: 3px; flex: 1 1 auto; background: #E8D7C6; }}
.sp-link.done {{ background: {ORANGE}; }}
.sp-head {{ display: flex; flex-wrap: wrap; align-items: baseline; gap: .2rem .5rem; }}
.sp-head .sp-right {{ margin-left: auto; }}
.sp-msgs {{ display: flex; flex-direction: column; gap: .5rem; margin-bottom: .5rem; }}
.sp-msg {{ max-width: 85%; padding: .45rem .7rem; border-radius: .75rem; border: 1px solid {LINE};
  background: {CARD}; overflow-wrap: anywhere; }}
.sp-msg.me {{ align-self: flex-end; background: {ORANGE_LIGHT}; border-color: {ORANGE_LIGHT}; }}
.sp-msg-meta {{ font-size: .75rem; color: {MUTED}; margin-bottom: .1rem; }}
.sp-docs {{ display: flex; flex-direction: column; gap: .35rem; }}
.sp-doc {{ display: flex; align-items: center; justify-content: space-between; gap: .5rem;
  padding: .45rem .7rem; border: 1px solid {LINE}; border-radius: .6rem; background: {CARD}; }}
.sp-kpis {{ display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: .6rem; margin-bottom: .75rem; }}
@media (min-width: 700px) {{ .sp-kpis {{ grid-template-columns: repeat(4, minmax(0, 1fr)); }} }}
.sp-kpi {{ background: {CARD}; border: 1px solid {LINE}; border-radius: .75rem; padding: .65rem .8rem; }}
.sp-kpi-label {{ font-size: .85rem; color: {MUTED}; }}
.sp-kpi-value {{ font-size: 1.6rem; font-weight: 600; line-height: 1.25; }}
.sp-kpi-delta {{ font-size: .8rem; }}
.sp-bars {{ display: flex; flex-direction: column; gap: .3rem; }}
.sp-bar-row {{ display: grid; grid-template-columns: minmax(6.5rem, 38%) 1fr 2.2rem; align-items: center;
  gap: .5rem; font-size: .88rem; }}
.sp-bar {{ height: 10px; background: {DATA}; border-radius: 0 4px 4px 0; }}
.sp-num {{ text-align: right; font-variant-numeric: tabular-nums; }}
.sp-table {{ width: 100%; border-collapse: collapse; font-size: .88rem; }}
.sp-table th {{ text-align: left; color: {MUTED}; font-weight: 600; border-bottom: 1px solid {LINE};
  padding: .3rem .3rem; }}
.sp-table td {{ border-bottom: 1px solid #F7EBDD; padding: .35rem .3rem; }}
.sp-table .sp-num {{ text-align: right; white-space: nowrap; }}
.sp-table-wrap {{ overflow-x: auto; max-width: 100%; }}
.sp-flow {{ display: flex; flex-wrap: wrap; align-items: center; gap: .4rem; margin: .1rem 0 .6rem; font-size: .92rem; }}
.sp-flow-step {{ display: inline-flex; align-items: center; gap: .35rem; color: {MUTED}; }}
.sp-flow-step.now {{ color: {INK}; font-weight: 700; }}
.sp-flow-n {{ width: 22px; height: 22px; border-radius: 999px; display: inline-flex; align-items: center;
  justify-content: center; font-size: .78rem; font-weight: 700; background: #F3EEE8; color: #5B4D42; }}
.sp-flow-step.now .sp-flow-n {{ background: {ORANGE}; color: {INK}; }}
.sp-flow-step.done .sp-flow-n {{ background: {ORANGE_LIGHT}; color: #9A3412; }}
.sp-flow-sep {{ width: 1.1rem; height: 2px; background: #E8D7C6; }}
.sp-cal {{ display: grid; grid-template-columns: repeat(7, minmax(0, 1fr)); gap: .3rem; margin-bottom: .6rem; }}
.sp-cal-h {{ font-size: .75rem; color: {MUTED}; text-align: center; }}
.sp-cal-d {{ background: {CARD}; border: 1px solid {LINE}; border-radius: .5rem; padding: .25rem .3rem;
  min-height: 3rem; font-size: .85rem; overflow: hidden; }}
.sp-cal-d.today {{ border: 2px solid {ORANGE}; font-weight: 700; }}
.sp-cal-d.past {{ background: transparent; color: {MUTED}; }}
.sp-cal-top {{ display: flex; justify-content: space-between; align-items: center; gap: .2rem; }}
.sp-cal-n {{ background: {ORANGE_LIGHT}; color: #9A3412; border-radius: 999px; font-size: .72rem; font-weight: 700;
  padding: 0 .4rem; }}
.sp-cal-item {{ font-size: .75rem; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; margin-top: .1rem; }}
@media (max-width: 640px) {{ .sp-cal-item {{ display: none; }} .sp-cal-d {{ min-height: 2.6rem; }} }}
@media (min-width: 769px) {{ .sp-cal-d {{ min-height: 5.2rem; }} }}
"""

# CRM screens only: rows that keep their button on the right on a phone, and white cards.
# st.container(key="line_..."), key="pair_..." (two equal columns) or border=True + key="card_...".
CRM_CSS = f"""
[class*="st-key-line_"] [data-testid="stHorizontalBlock"],
[class*="st-key-card_"] [data-testid="stHorizontalBlock"],
[class*="st-key-pair_"] [data-testid="stHorizontalBlock"] {{ flex-wrap: nowrap !important; align-items: center; }}
[class*="st-key-line_"] [data-testid="stColumn"],
[class*="st-key-card_"] [data-testid="stColumn"],
[class*="st-key-pair_"] [data-testid="stColumn"] {{ min-width: 0 !important; }}
[class*="st-key-card_"] [data-testid="stColumn"] button p, .st-key-line_title button p {{ white-space: nowrap; }}
[class*="st-key-card_"] [data-testid="stMarkdownContainer"] {{ margin-bottom: 0; }}
[data-testid="stVerticalBlockBorderWrapper"]:has(> [class*="st-key-card_"]),
[data-testid="stVerticalBlockBorderWrapper"]:has(> div > [class*="st-key-card_"]) {{
  background: {CARD}; border-color: {LINE} !important; border-radius: .75rem; padding: .55rem .75rem !important; }}
.st-key-lost_box [data-testid="stPopover"] {{ display: flex; justify-content: flex-end; }}
.st-key-lost_box [data-testid="stPopover"] button {{ background: transparent !important; border: none !important;
  box-shadow: none !important; color: {MUTED} !important; min-height: 44px !important; padding: 0 .2rem !important;
  text-decoration: underline; }}
[class*="st-key-name_"] button {{ background: transparent !important; border: none !important;
  box-shadow: none !important; padding: 0 !important; min-height: 32px; justify-content: flex-start; text-align: left; }}
[class*="st-key-name_"] {{ margin-bottom: -.75rem; }}
[class*="st-key-name_"] button p {{ font-weight: 700; font-size: 1rem; text-decoration: underline;
  text-decoration-color: #D4B9A0; text-underline-offset: 3px; }}
/* Navigation (components.nav): sidebar on a PC, bar fixed at the bottom on a phone. */
[data-testid="stSidebar"] {{ background: {CARD}; border-right: 1px solid {LINE}; }}
[data-testid="stSidebar"] .sp-brand {{ margin-bottom: .1rem; }}
[data-testid="stSidebar"] .sp-muted {{ margin-bottom: .9rem; }}
[class*="st-key-navside_"] a {{ min-height: 44px; border-radius: .6rem; padding-left: .6rem; }}
[class*="st-key-navside_on"] a, [class*="st-key-navbtm_on"] a {{ background: {ORANGE_LIGHT}; }}
[class*="st-key-navside_on"] a *, [class*="st-key-navbtm_on"] a * {{ font-weight: 700; color: {INK}; }}
.st-key-navbar {{ display: none; }}
@media (max-width: 768px) {{
  [data-testid="stSidebar"], [data-testid="stSidebarCollapsedControl"] {{ display: none !important; }}
  .st-key-navbar {{ display: flex; position: fixed; left: 0; right: 0; bottom: 0; z-index: 1000;
    width: 100vw !important; box-sizing: border-box;
    background: {CARD}; border-top: 1px solid {LINE}; padding: .25rem .4rem calc(.25rem + env(safe-area-inset-bottom)); }}
  .st-key-navbar [data-testid="stHorizontalBlock"] {{ flex-wrap: nowrap !important; gap: .25rem;
    justify-content: space-around; }}
  .st-key-navbar > div, .st-key-navbar [data-testid="stElementContainer"],
  .st-key-navbar [data-testid="stHorizontalBlock"] {{ width: 100% !important; }}   /* Streamlit sets pixel widths */
  .st-key-navbar [data-testid="stColumn"] {{ min-width: 0 !important; }}
  .st-key-navbar [data-testid="stPageLink"], .st-key-navbar [data-testid="stPageLink"] > div {{ width: 100%; }}
  .st-key-navbar a {{ width: 100%; flex-direction: column; justify-content: center; align-items: center; gap: 0;
    min-height: 52px; padding: .2rem 0; border-radius: .6rem; }}
  .st-key-navbar a p {{ font-size: .75rem; white-space: nowrap; }}
  [data-testid="stMainBlockContainer"]:has(.st-key-navbar) {{ padding-bottom: 6rem; }}
  body:has(input:focus, textarea:focus) .st-key-navbar {{ display: none; }}   /* never over a field being typed */
}}
@media (min-width: 769px) {{
  [data-testid="stMainBlockContainer"]:has(.st-key-navbar) {{ max-width: 1240px; padding-left: 2.5rem;
    padding-right: 2.5rem; }}
  [class*="st-key-card_"] [data-testid="stColumn"]:last-child {{ flex: 0 0 9rem !important; }}   /* compact row button */
  [data-testid="stSidebar"] [class*="st-key-navside_"] {{ margin-bottom: -.7rem; }}
}}
"""


def apply(crm: bool = True) -> None:
    """Put the styles on the page (call right after st.set_page_config)."""
    st.markdown(f"<style>{BASE_CSS}{CRM_CSS if crm else ''}</style>", unsafe_allow_html=True)


def esc(text) -> str:
    """Text typed by a person, safe inside HTML (no tags, no math, no blank line)."""
    return html.escape("" if text is None else str(text)).replace("$", "&#36;").replace("\n", "<br>")


def plain(text) -> str:
    """Text typed by a person, safe inside st.markdown: shown as written (no link, bold or math)."""
    return re.sub(r"([\\`*_\[\]()#$<>~|])", r"\\\1", "" if text is None else str(text))


def show(fragment: str) -> None:
    st.markdown(fragment, unsafe_allow_html=True)


def chip(text: str, kind: str = "neutral") -> str:
    bg, fg = CHIPS[kind]
    return f'<span class="sp-chip" style="background:{bg};color:{fg}">{esc(text)}</span>'


def steps(position: int, total: int, labels: list[str] | None = None) -> str:
    """The 7 steps as dots: done (check), current (ring), next (gray ring). Labels show on hover."""
    parts = []
    for i in range(1, total + 1):
        tip = f' title="{i}. {esc(labels[i - 1])}"' if labels else ""
        if i > 1:
            parts.append(f'<span class="sp-link{" done" if i <= position else ""}"></span>')
        if i < position:
            parts.append(f'<span class="sp-dot done"{tip}>{_CHECK}</span>')
        else:
            parts.append(f'<span class="sp-dot {"now" if i == position else "next"}"{tip}></span>')
    return f'<div class="sp-steps" role="img" aria-label="Étape {position} sur {total}">{"".join(parts)}</div>'


def flow(labels: list[str], current: int) -> str:
    """The steps of a task (1 Facture, 2 Devis, 3 Envoi): done, current, next."""
    items = []
    for i, label in enumerate(labels):
        kind = "done" if i < current else "now" if i == current else "next"
        mark = _CHECK if i < current else str(i + 1)
        items.append(f'<span class="sp-flow-step {kind}"><span class="sp-flow-n">{mark}</span>{esc(label)}</span>')
    sep = '<span class="sp-flow-sep"></span>'
    return f'<div class="sp-flow" aria-label="Étape {current + 1} sur {len(labels)}">{sep.join(items)}</div>'


def kpis(tiles: list[tuple[str, str, str, str]]) -> str:
    """Stat tiles: (label, value, delta text, delta kind: up | down | flat)."""
    colors = {"up": "#166534", "down": "#991B1B", "flat": MUTED}
    cells = "".join(
        f'<div class="sp-kpi"><div class="sp-kpi-label">{esc(label)}</div>'
        f'<div class="sp-kpi-value">{esc(value)}</div>'
        f'<div class="sp-kpi-delta" style="color:{colors[kind]}">{delta}</div></div>'
        for label, value, delta, kind in tiles)
    return f'<div class="sp-kpis">{cells}</div>'


def bars(rows: list[tuple[str, int]], unit: str = "") -> str:
    """One series as horizontal bars: label, bar, value (the value is always written)."""
    top = max([n for _, n in rows] + [1])
    out = []
    for label, n in rows:
        width = f"{100 * n / top:.1f}%" if n else "0"
        tip = esc(f"{label} : {n} {unit}".strip())
        out.append(f'<div class="sp-bar-row" title="{tip}"><span>{esc(label)}</span>'
                   f'<span><div class="sp-bar" style="width:{width}"></div></span>'
                   f'<span class="sp-num">{n}</span></div>')
    return f'<div class="sp-bars">{"".join(out)}</div>'


def table(headers: list[str], rows: list[list], numeric_from: int = 1) -> str:
    """Small table; columns from `numeric_from` on are numbers (right aligned)."""
    def cell(tag: str, i: int, value) -> str:
        cls = ' class="sp-num"' if i >= numeric_from else ""
        return f"<{tag}{cls}>{esc(value)}</{tag}>"
    head = "".join(cell("th", i, h) for i, h in enumerate(headers))
    body = "".join("<tr>" + "".join(cell("td", i, v) for i, v in enumerate(row)) + "</tr>" for row in rows)
    return (f'<div class="sp-table-wrap"><table class="sp-table"><thead><tr>{head}</tr></thead>'
            f'<tbody>{body}</tbody></table></div>')


WEEKDAYS = ["Lun", "Mar", "Mer", "Jeu", "Ven", "Sam", "Dim"]


def calendar(days: list, names: dict, today) -> str:
    """Weeks of reminders, Monday first: the day, how many reminders, and (on a PC) the names.
    The list under it says the same in words."""
    cells = [f'<div class="sp-cal-h">{d}</div>' for d in WEEKDAYS]
    for d in days:
        who = names.get(d, [])
        kind = " today" if d == today else " past" if d < today else ""
        count = f'<span class="sp-cal-n">{len(who)}</span>' if who else ""
        items = "".join(f'<div class="sp-cal-item">{esc(n)}</div>' for n in who[:2])
        if len(who) > 2:
            items += f'<div class="sp-cal-item">+{len(who) - 2}</div>'
        cells.append(f'<div class="sp-cal-d{kind}"><div class="sp-cal-top"><span>{d.day}</span>{count}</div>'
                     f'{items}</div>')
    total = sum(len(v) for v in names.values())
    return (f'<div class="sp-cal" role="img" aria-label="Agenda : {total} rappel(s) sur deux semaines">'
            f'{"".join(cells)}</div>')


def section(title: str) -> None:
    show(f'<div class="sp-section">{esc(title)}</div>')
