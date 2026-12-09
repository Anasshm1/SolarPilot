"""Charts of the report (matplotlib). Usage: py -I charts_rapport.py OUT_DIR"""
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import ListedColormap
from matplotlib.patches import FancyBboxPatch

OUT = Path(sys.argv[1])
INK, MUTED, GRID, ACCENT, BLUE, LIGHT = "#1e1e1e", "#5e5e5e", "#e2e2e2", "#2670d6", "#8a8a85", "#e4eefb"
plt.rcParams.update({"font.family": ["Times New Roman", "DejaVu Sans"], "font.size": 12, "text.color": INK, "axes.labelcolor": INK,
                     "xtick.color": MUTED, "ytick.color": MUTED, "axes.edgecolor": GRID})


def clean(ax):
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)


def save(fig, name, note=""):
    if note:
        fig.text(0.01, 0.01, note, fontsize=10.5, color=MUTED)
    fig.tight_layout(rect=(0, 0.07 if note else 0, 1, 1))
    fig.savefig(OUT / name, dpi=200)
    plt.close(fig)


# 1. Features announced by each tool (data: vendor pages, Dec 5, 2026)
features = ["Suivi du dossier PROSOL / STEG", "Espace client final", "Lecture de la facture STEG (photo)",
            "Devis PDF", "Conception du toit (3D)", "Site web de l'installateur", "IA intégrée", "Pensé pour le téléphone"]
tools = ["SolarPilot", "Heliopt", "PVOS Pro", "iColl", "Reonic", "OpenSolar", "Odoo"]
m = [[2, 2, 1, 1, 0, 0, 1], [2, 0, 0, 0, 0, 0, 1], [2, 0, 0, 0, 0, 0, 0], [2, 2, 2, 2, 2, 2, 2],
     [0, 1, 2, 2, 2, 2, 0], [2, 0, 0, 0, 0, 0, 1], [2, 2, 0, 0, 2, 2, 1], [2, 0, 0, 2, 0, 0, 1]]
assert len(m) == len(features) and all(len(r) == len(tools) for r in m)
fig, ax = plt.subplots(figsize=(8, 3.9))
ax.imshow(m, cmap=ListedColormap(["#f0f0f0", "#c8dbf5", ACCENT]), vmin=0, vmax=2, aspect="auto")
for y, row in enumerate(m):
    for x, v in enumerate(row):
        ax.text(x, y, ["–", "~", "✓"][v], ha="center", va="center", color="white" if v == 2 else INK, fontsize=12)
ax.set_xticks(range(len(tools)), tools, fontweight="bold", color=INK)
ax.xaxis.tick_top()
ax.set_yticks(range(len(features)), features, color=INK)
ax.set_xticks([x - 0.5 for x in range(1, len(tools))], minor=True)
ax.set_yticks([y - 0.5 for y in range(1, len(features))], minor=True)
ax.grid(which="minor", color="white", linewidth=2)
ax.tick_params(length=0, which="both")
for s in ax.spines.values():
    s.set_visible(False)
save(fig, "fonctions.png", "✓ annoncé      ~ partiel ou pas adapté à la Tunisie      – non annoncé")

# 2. Monthly price for a 10-person team (approx. 1 USD = 2.9 DT)
rows = [("OpenSolar", 0, "gratuit (conception et devis)"), ("SolarPilot Pro", 79, "79 DT, toute l'équipe"),
        ("Odoo Standard", 10 * 31.10 * 2.9, "≈ 900 DT (31,10 $ par utilisateur)")]
fig, ax = plt.subplots(figsize=(8, 1.8))
for i, (n, v, label) in enumerate(rows):
    ax.barh(i, max(v, 4), color=ACCENT if n.startswith("SolarPilot") else "#8a8a85", height=0.55)
    ax.text(max(v, 4) + 15, i, label, va="center", color=INK)
ax.set_yticks(range(len(rows)), [r[0] for r in rows], color=INK)
ax.invert_yaxis()
ax.set_xlim(0, 1300)
ax.set_xlabel("DT par mois, pour une équipe de 10 personnes")
ax.grid(axis="x", color=GRID, linewidth=0.8)
ax.set_axisbelow(True)
clean(ax)
save(fig, "prix.png")

# 3. Year-1 cash (same rules as the business plan: 600 DT fixed per month, 1 000 DT to create the company,
#    5 % of clients leave each month, 2 DT variable cost per client). Average price 62.1 DT (60/30/10 mix).
months = "déc. janv. févr. mars avr. mai juin juil. août sept. oct. nov.".split()
price = 0.6 * 79 + 0.3 * 39 + 0.1 * 30
base = [0, 0, 2, 2, 2, 2, 3, 3, 3, 3, 3, 3]


def cash_curve(new):
    active = cash = 0.0
    out = []
    for i, n in enumerate(new):
        active = active * 0.95 + n
        cash += active * price - (600 + 2 * active + (1000 if i == 0 else 0))
        out.append(cash)
    return out


main, late = cash_curve(base), cash_curve([0] + base[:-1])
assert round(min(main)) == -3457 and round(main[-1] + 0) == round(main[-1])
fig, ax = plt.subplots(figsize=(8, 2.7))
ax.axhline(0, color=MUTED, linewidth=1)
ax.plot(months, main, color=ACCENT, linewidth=2.2, marker="o", markersize=6, markeredgecolor="white",
        markeredgewidth=1.5, label="Prévision prudente")
ax.plot(months, late, color="#8a8a85", linewidth=2, linestyle="--", label="Si les ventes ont 1 mois de retard")
low = main.index(min(main))
ax.annotate(f"point le plus bas : {min(main):,.0f} DT".replace(",", " ").replace("-", "−"), (low, min(main)),
            xytext=(3.6, -2650), color=INK, fontsize=11, arrowprops={"arrowstyle": "-", "color": MUTED})
ax.annotate(f"fin d'année : {main[-1]:,.0f} DT".replace(",", " ").replace("-", "−"), (11, main[-1]), xytext=(8.3, main[-1] + 550),
            color=INK, fontsize=11, arrowprops={"arrowstyle": "-", "color": MUTED})
ax.set_ylabel("Trésorerie cumulée (DT)")
ax.set_ylim(-4600, 1000)
ax.grid(axis="y", color=GRID, linewidth=0.8)
ax.legend(frameon=False, loc="upper left", bbox_to_anchor=(0.15, 0.8))
clean(ax)
save(fig, "tresorerie.png")
print("low", round(min(main)), "end", round(main[-1]), "late low", round(min(late)), "late end", round(late[-1]))

# 4. The three steps of the model
fig, ax = plt.subplots(figsize=(8, 2.3))
steps = [("Aujourd'hui", "L'abonnement", "Au dossier · Essentiel 39 DT\nPro 79 DT", "compté dans les chiffres"),
         ("Plus tard", "Les services\naprès la pose", "batterie, entretien", "non compté"),
         ("Un jour", "Être payé\nplus vite", "avec une banque\npartenaire, à vérifier", "non compté")]
for i, (when, title, detail, status) in enumerate(steps):
    h = 1.25 + i * 0.35
    counted = i == 0
    ax.add_patch(FancyBboxPatch((i * 1.05, 0), 0.95, h, boxstyle="round,pad=0,rounding_size=0.05",
                                facecolor=LIGHT if counted else "white", edgecolor=ACCENT if counted else BLUE, linewidth=1.8 if counted else 1.3,
                                linestyle="-" if counted else (0, (4, 3))))
    ax.text(i * 1.05 + 0.475, h + 0.1, when, ha="center", va="bottom", fontweight="bold", fontsize=12.5)
    ax.text(i * 1.05 + 0.475, h - 0.14, title, ha="center", va="top", fontweight="bold", fontsize=12)
    ax.text(i * 1.05 + 0.475, h - 0.78, detail, ha="center", va="top", fontsize=10.5)
    ax.text(i * 1.05 + 0.475, -0.1, status, ha="center", va="top", fontsize=10.5, style="italic", color=INK)
ax.set_xlim(-0.05, 3.15)
ax.set_ylim(-0.45, 2.45)
ax.axis("off")
save(fig, "trois_temps.png")
print("ok")
