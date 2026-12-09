"""Use case diagram of SolarPilot, drawn at its printed size (15 cm) so the text prints at 8.8 pt.
Usage: py -I cas_utilisation.py OUT_DIR"""
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, Ellipse, FancyArrowPatch, FancyBboxPatch

OUT = Path(sys.argv[1])
INK, MUTED, GREY, ACCENT, LIGHT = "#1e1e1e", "#5e5e5e", "#8a8a85", "#2670d6", "#e4eefb"
plt.rcParams.update({"font.family": ["Times New Roman", "DejaVu Sans"], "font.size": 8.8})
W, H = 15.0, 10.5          # cm
EW, EH = 3.8, 0.86         # use case ellipse
fig = plt.figure(figsize=(W / 2.54, H / 2.54))
ax = fig.add_axes([0, 0, 1, 1])
ax.set_xlim(0, W)
ax.set_ylim(H, 0)
ax.set_aspect("equal")
ax.axis("off")


def box(x0, y0, x1, y1, title):
    ax.add_patch(FancyBboxPatch((x0, y0), x1 - x0, y1 - y0, boxstyle="round,pad=0,rounding_size=0.15", fc="white", ec=GREY, lw=1))
    ax.text((x0 + x1) / 2, y0 + 0.32, title, ha="center", va="center", fontweight="bold", fontsize=9, color=INK)


def usecase(cx, cy, text, highlight=False):
    ax.add_patch(Ellipse((cx, cy), EW, EH, fc=LIGHT if highlight else "white", ec=ACCENT if highlight else GREY,
                         lw=1.2 if highlight else 1))
    ax.text(cx, cy, text, ha="center", va="center", color=INK, linespacing=1.05, fontweight="bold" if highlight else "normal")
    return (cx - EW / 2, cy), (cx + EW / 2, cy)          # left and right edge, where lines attach


def actor(x, top, label):
    kw = {"color": GREY, "lw": 1.1, "solid_capstyle": "round"}
    ax.add_patch(Circle((x, top + 0.17), 0.17, fc="white", ec=GREY, lw=1.1))
    ax.plot([x, x], [top + 0.34, top + 0.78], **kw)
    ax.plot([x - 0.3, x + 0.3], [top + 0.48, top + 0.48], **kw)
    ax.plot([x, x - 0.24], [top + 0.78, top + 1.12], **kw)
    ax.plot([x, x + 0.24], [top + 0.78, top + 1.12], **kw)
    ax.text(x, top + 1.22, label, ha="center", va="top", color=INK, linespacing=1.05)
    return (x - 0.32, top + 0.55), (x + 0.32, top + 0.55)


def link(p, q):
    ax.plot([p[0], q[0]], [p[1], q[1]], color=GREY, lw=0.9)


def dependency(y_from, y_to, label):
    """Dashed UML dependency between two use cases of the CRM column, with its stereotype."""
    ax.annotate("", xy=(4.05, y_to), xytext=(4.05, y_from),
                arrowprops={"arrowstyle": "->", "color": GREY, "lw": 0.9, "linestyle": (0, (3, 2)), "shrinkA": 0, "shrinkB": 0})
    ax.text(4.2, (y_from + y_to) / 2, label, va="center", style="italic", color=MUTED, fontsize=8)


# CRM, left column: a quote always reads the bill (include); the roof estimate is optional (extend)
box(1.95, 0.25, 6.15, 8.75, "CRM (équipe)")
u4 = usecase(4.05, 1.2, "Voir le travail du jour\net le tableau de bord")
u_roof = usecase(4.05, 2.35, "Estimer le toit\n(photo 360°)", highlight=True)
u5 = usecase(4.05, 3.5, "Faire un devis")
u_bill = usecase(4.05, 4.65, "Lire la facture STEG", highlight=True)
u7 = usecase(4.05, 5.8, "Suivre le dossier :\nétape, papiers, relances")
u8 = usecase(4.05, 6.95, "Envoyer le lien\npar WhatsApp")
u9 = usecase(4.05, 8.1, "Gérer l'équipe\net les réglages")
dependency(2.35 + EH / 2, 3.5 - EH / 2, "«extend»")      # the roof extends the quote
dependency(3.5 + EH / 2, 4.65 - EH / 2, "«include»")     # the quote includes the bill
commercial = actor(0.95, 2.9, "Commercial")
responsable = actor(0.95, 7.35, "Responsable")
ia = actor(7.2, 2.95, "IA Gemini\n(Google)")
for u in (u4, u5, u7, u8):
    link(commercial[1], u[0])
link(responsable[1], u9[0])
link(u_roof[1], ia[0])
link(u_bill[1], ia[0])
ax.add_patch(FancyArrowPatch((0.95, 7.32), (0.95, 4.65), arrowstyle="-|>,head_length=0.7,head_width=0.45", mutation_scale=12,
                             fc="white", ec=GREY, lw=0.9, shrinkA=0, shrinkB=0))     # Responsable is a kind of Commercial

# Site and customer space, right column
box(8.25, 0.25, 12.45, 4.05, "Site de l'installateur")
u1 = usecase(10.35, 1.25, "Voir les services,\nles étapes et les avis")
u2 = usecase(10.35, 2.35, "Demander\nà être rappelé")
u3 = usecase(10.35, 3.45, "Redemander le lien\nde son espace")
box(8.25, 4.35, 12.45, 10.3, "Espace client (téléphone)")
u10 = usecase(10.35, 5.35, "Suivre son dossier")
u11 = usecase(10.35, 6.45, "Accepter le devis")
u12 = usecase(10.35, 7.55, "Envoyer un papier")
u13 = usecase(10.35, 8.65, "Poser une question,\nsignaler un problème")
u14 = usecase(10.35, 9.75, "Donner un avis,\nrecommander un voisin")
visiteur = actor(13.75, 1.2, "Visiteur")
client = actor(13.75, 5.6, "Client final")
for u in (u1, u2):
    link(visiteur[0], u[1])
for u in (u3, u10, u11, u12, u13, u14):
    link(client[0], u[1])

fig.savefig(OUT / "cas_utilisation.png", dpi=300)
print("ok")
