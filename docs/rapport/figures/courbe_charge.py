"""Load-test curve for report chapter 5 (v2: FastAPI + React, measured Dec 9, 2026 with scripts/loadtest.py,
one API process, no Nginx). Usage: py -I courbe_charge.py OUT_DIR"""
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

OUT = Path(sys.argv[1])
INK, MUTED, GRID = "#1e1e1e", "#5e5e5e", "#e2e2e2"
users = [10, 25, 50, 100]
series = [  # p95 in seconds (the slowest 5 %)
    ("Écran d'accueil (p95)", [0.04, 0.02, 0.65, 0.74], "#2670d6", "s"),
    ("Connexion (p95)", [0.18, 0.73, 0.71, 0.86], "#8a8a85", "o"),
]
plt.rcParams.update({"font.family": ["Times New Roman", "DejaVu Sans"], "font.size": 12})
fig, ax = plt.subplots(figsize=(7.5, 3.8))
ax.axhline(1, color=MUTED, linewidth=1, linestyle=":")
ax.text(104, 1.04, "1 seconde : confortable", ha="right", va="bottom", color=MUTED, fontsize=10.5)
for name, values, color, marker in series:
    ax.plot(users, values, color=color, linewidth=2, marker=marker, markersize=8,
            markeredgecolor="white", markeredgewidth=2, label=name)
ax.annotate("0,74 s", (100, 0.74), xytext=(100, 0.52), ha="center", color=INK, fontsize=11)
ax.set_xticks(users, [f"{u}" for u in users])
ax.set_xlabel("Utilisateurs très actifs en même temps (un écran rechargé toutes les 2 à 4 s)", color=INK)
ax.set_ylabel("Secondes", color=INK)
ax.set_ylim(0, 1.3)
ax.set_xlim(4, 106)
ax.grid(axis="y", color=GRID, linewidth=0.8)
for side in ("top", "right"):
    ax.spines[side].set_visible(False)
for side in ("left", "bottom"):
    ax.spines[side].set_color(GRID)
ax.tick_params(colors=MUTED)
ax.legend(frameon=False, loc="upper left", labelcolor=INK)
fig.tight_layout()
fig.savefig(OUT / "charge.png", dpi=200)
print("ok")
