"""The diagrams of the v2 stack (React + FastAPI), drawn as SVG in the style of the other figures
(Times, grey #8a8a85, blue components), then turned into PNG by Edge. No PlantUML needed.
3 and 6: UML deployment diagrams (3D nodes, execution environments, artifacts, communication paths).
4: UML class diagram, typed, checked against solarpilot/db/schema.sql.
5: UML sequence diagram of the bill reading, through the API (checked against solarpilot/api.py).
7: the code layers (not UML).
Usage: py -I schemas_v2.py OUT_DIR"""
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageChops

OUT = Path(sys.argv[1])
EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
GREY, BLUE, LIGHT, INK, SOFT = "#8a8a85", "#2670d6", "#e4eefb", "#1e1e1e", "#5e5e5e"
HALO = 'paint-order="stroke" stroke="#fff" stroke-width="5" stroke-linejoin="round"'   # labels stay readable over lines


def esc(t):
    return t.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def label(x, y, t, anchor="middle", italic=True, size=13, color=SOFT, bold=False):
    style = ' font-style="italic"' if italic else ""
    weight = ' font-weight="bold"' if bold else ""
    return (f'<text x="{x}" y="{y}" text-anchor="{anchor}"{style}{weight} fill="{color}" font-size="{size}" {HALO}>'
            f'{esc(t)}</text>')


def box(x, y, w, h, lines, kind="node", bold_first=False):
    fill, stroke = (LIGHT, BLUE) if kind == "comp" else ("#ffffff", GREY)
    dash = ' stroke-dasharray="6 4"' if kind == "plan" else ""
    out = [f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="10" fill="{fill}" stroke="{stroke}" stroke-width="1.4"{dash}/>']
    top = y + h / 2 - (len(lines) - 1) * 9
    for i, t in enumerate(lines):
        weight = "bold" if (bold_first and i == 0) else "normal"
        out.append(f'<text x="{x + w / 2}" y="{top + i * 18 + 5}" text-anchor="middle" font-weight="{weight}">{esc(t)}</text>')
    return "\n".join(out)


def group(x, y, w, h, title, dashed=False, bottom=False):
    dash = ' stroke-dasharray="6 4"' if dashed else ""
    ty = y + h - 10 if bottom else y + 22
    return (f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="12" fill="none" stroke="{GREY}" stroke-width="1.4"{dash}/>'
            f'<text x="{x + 12}" y="{ty}" font-weight="bold">{esc(title)}</text>')


def render(name, width, height, body):
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}"
  font-family="Times New Roman" font-size="14" fill="{INK}">
<defs>
<marker id="a" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="8" markerHeight="8" orient="auto-start-reverse">
<path d="M0,0 L10,5 L0,10 z" fill="{GREY}"/></marker>
<marker id="o" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="9" markerHeight="9" orient="auto-start-reverse">
<path d="M0,0 L10,5 L0,10" fill="none" stroke="{GREY}" stroke-width="1.3"/></marker>
</defs>
<rect width="100%" height="100%" fill="#fff"/>{body}</svg>'''
    with tempfile.TemporaryDirectory() as tmp:
        page = Path(tmp) / "p.html"
        page.write_text(f'<!doctype html><meta charset="utf-8"><body style="margin:0;background:#fff">{svg}</body>', encoding="utf-8")
        shot = Path(tmp) / "s.png"
        subprocess.run([EDGE, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--force-device-scale-factor=2.5",
                        f"--window-size={width},{height}", f"--screenshot={shot}", page.as_uri()],
                       check=True, capture_output=True, timeout=60)
        img = Image.open(shot).convert("RGB")
        bbox = ImageChops.difference(img, Image.new("RGB", img.size, "white")).getbbox()
        img.crop((max(bbox[0] - 20, 0), max(bbox[1] - 20, 0), bbox[2] + 20, bbox[3] + 20)).save(OUT / name)
    print("ok", name)


# ---------- UML deployment notation ----------
D = 12   # depth of the 3D node


def node(x, y, w, h, stereo, name, dashed=False, fill="#ffffff", stroke=GREY, center=False):
    """A UML node: a 3D box; the stereotype and the name at the top (or centred for a leaf node)."""
    dash = ' stroke-dasharray="6 4"' if dashed else ""
    s = f'stroke="{stroke}" stroke-width="1.4"{dash}'
    out = [f'<polygon points="{x},{y + D} {x + D},{y} {x + w + D},{y} {x + w},{y + D}" fill="#f4f4f2" {s}/>',
           f'<polygon points="{x + w},{y + D} {x + w + D},{y} {x + w + D},{y + h} {x + w},{y + h + D}" fill="#ececea" {s}/>',
           f'<rect x="{x}" y="{y + D}" width="{w}" height="{h}" fill="{fill}" {s}/>']
    if center:
        cy = y + D + h / 2
        out.append(f'<text x="{x + w / 2}" y="{cy - 3}" text-anchor="middle" font-size="12" fill="{SOFT}">«{esc(stereo)}»</text>')
        for i, t in enumerate(name.split("\n")):
            out.append(f'<text x="{x + w / 2}" y="{cy + 15 + i * 17}" text-anchor="middle" font-weight="bold">{esc(t)}</text>')
    else:
        out.append(f'<text x="{x + 10}" y="{y + D + 18}" font-size="12" fill="{SOFT}">«{esc(stereo)}»</text>')
        out.append(f'<text x="{x + 10}" y="{y + D + 36}" font-weight="bold">{esc(name)}</text>')
    return "\n".join(out)


def env(x, y, w, h, name, dashed=False):
    """An execution environment (a node inside a node), drawn flat to keep the nesting readable."""
    dash = ' stroke-dasharray="6 4"' if dashed else ""
    return (f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="#fbfbfa" stroke="{GREY}" stroke-width="1.3"{dash}/>'
            f'<text x="{x + 8}" y="{y + 16}" font-size="12" fill="{SOFT}">«executionEnvironment»</text>'
            f'<text x="{x + 8}" y="{y + 33}" font-weight="bold">{esc(name)}</text>')


def artifact(x, y, w, h, name, sub=""):
    """A UML artifact: a rectangle with the document icon at the top right."""
    ix, iy = x + w - 20, y + 7
    return (f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{LIGHT}" stroke="{BLUE}" stroke-width="1.3"/>'
            f'<path d="M{ix},{iy} h8 l5,5 v11 h-13 z M{ix + 8},{iy} v5 h5" fill="#fff" stroke="{BLUE}" stroke-width="1"/>'
            f'<text x="{x + 8}" y="{y + 16}" font-size="11.5" fill="{SOFT}">«artifact»</text>'
            f'<text x="{x + 8}" y="{y + 33}">{esc(name)}</text>'
            + (f'<text x="{x + 8}" y="{y + 50}" font-size="12.5" fill="{SOFT}">{esc(sub)}</text>' if sub else ""))


def path(x1, y1, x2, y2, text="", dashed=False, lx=None, ly=None, anchor="middle"):
    """A communication path (no arrow in UML deployment) with its protocol."""
    dash = ' stroke-dasharray="6 4"' if dashed else ""
    t = label((x1 + x2) / 2 if lx is None else lx, (y1 + y2) / 2 - 6 if ly is None else ly, text, anchor) if text else ""
    return f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{GREY}" stroke-width="1.4"{dash}/>{t}'


# 3. deployment today: one PC of the installer serves everything on the local Wi-Fi
render("3_deploiement_actuel.png", 1180, 600, "\n".join([
    node(10, 20, 210, 110, "device", "Téléphone du client\nou du visiteur", center=True),
    node(10, 400, 210, 110, "device", "PC ou téléphone\nde l'équipe", center=True),
    node(300, 215, 170, 100, "device", "Routeur Wi-Fi", center=True),
    node(550, 20, 400, 520, "device", "PC serveur de l'installateur"),
    env(570, 90, 360, 150, "Python 3 · uvicorn · port 8502"),
    artifact(585, 135, 160, 92, "api.py", "FastAPI, 55 routes"),
    artifact(755, 135, 160, 92, "web/dist/", "écrans React"),
    env(570, 255, 360, 105, "Python 3 · Tornado · port 8600"),
    artifact(585, 300, 330, 48, "website/ : site de l'installateur"),
    artifact(570, 378, 175, 62, "solarpilot.db", "SQLite, mode WAL"),
    artifact(755, 378, 175, 62, "storage/uploads/", "photos, PDF"),
    label(750, 475, "Un seul processus sert l'API et les écrans.", italic=True),
    label(750, 495, "La base et les fichiers restent sur ce PC.", italic=True),
    node(1010, 150, 150, 100, "device", "Serveurs\nGoogle", center=True),
    node(290, 440, 170, 90, "device", "WhatsApp\n(Meta)", center=True, dashed=True),
    path(220, 80, 300, 245, "Wi-Fi · HTTP(S)", lx=240, ly=165, anchor="start"),
    path(220, 455, 300, 300, "Wi-Fi · HTTP(S), JSON", lx=240, ly=395, anchor="start"),
    path(470, 245, 570, 165, ":8502", lx=520, ly=192),
    path(470, 290, 570, 305, ":8600", lx=520, ly=288),
    path(930, 165, 1010, 205, "HTTPS 443", lx=970, ly=170),
    path(220, 490, 290, 495, "wa.me", dashed=True, lx=255, ly=480),
]))

# 6. target deployment: Nginx in front of several copies of the API, in Docker
render("6_deploiement_cible.png", 1180, 790, "\n".join([
    node(160, 10, 230, 80, "device", "Navigateurs\nde l'équipe", center=True),
    node(720, 10, 230, 80, "device", "Téléphones des clients\net des visiteurs", center=True),
    node(20, 150, 1120, 450, "device", "Serveur en ligne (VPS Linux)"),
    env(370, 210, 380, 70, "Nginx : TLS 1.2 / 1.3, HSTS"),
    env(40, 340, 1080, 165, "Docker (deploy/docker-compose.yml)"),
    env(55, 385, 250, 105, "conteneur api · copie 1"),
    artifact(65, 425, 230, 52, "api.py + web/dist/"),
    env(320, 385, 250, 105, "conteneur api · copie N"),
    artifact(330, 425, 230, 52, "api.py + web/dist/"),
    env(585, 385, 250, 105, "conteneur site"),
    artifact(595, 425, 230, 52, "website/ (Tornado)"),
    artifact(850, 385, 255, 105, "volume partagé", "solarpilot.db + fichiers"),
    label(580, 580, "Nginx garde chaque navigateur sur la même copie (cookie sp_node).", italic=True),
    node(20, 650, 220, 80, "device", "Serveurs Google\n(API Gemini)", center=True),
    node(470, 650, 220, 80, "device", "Sauvegardes\nhors serveur", center=True),
    node(720, 650, 210, 80, "device", "PostgreSQL\n(prévu)", dashed=True, center=True),
    node(950, 650, 200, 80, "device", "Stockage de fichiers\n(prévu)", dashed=True, center=True),
    path(275, 102, 470, 210, "HTTPS 443", lx=345, ly=128, anchor="end"),
    path(835, 102, 650, 210, "HTTPS 443", lx=765, ly=128, anchor="start"),
    path(450, 280, 180, 385, "HTTP", lx=290, ly=318, anchor="end"),
    path(560, 280, 445, 385, "HTTP", lx=490, ly=318, anchor="end"),
    path(670, 280, 710, 385, "HTTP · X-Real-IP", lx=700, ly=318, anchor="start"),
    path(180, 490, 130, 650, "HTTPS 443", lx=165, ly=620, anchor="start"),
    path(890, 490, 580, 650, "scripts/backup.py", lx=700, ly=620, anchor="end"),
    path(970, 490, 825, 650, "migration", dashed=True, lx=880, ly=620, anchor="end"),
    path(1060, 490, 1050, 650, "", dashed=True),
    label(580, 775, "Trait plein : en place dans deploy/ (Dockerfile, docker-compose.yml, nginx.conf). Pointillés : prévu.",
          italic=False, size=13),
]))


# ---------- UML class diagram ----------
def klass(x, y, name, attrs, stereo="", f=13.5):
    """A class box: name compartment, typed attributes; returns its size for the links. f: font size."""
    k = f / 13.5
    w = max([len(name) * 9 * k] + [len(a) * 7.1 * k for a in attrs]) + 22
    head = (44 if stereo else 30) * k
    lh = 18 * k
    h = head + 8 + len(attrs) * lh
    out = [f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="4" fill="#fff" stroke="{GREY}" stroke-width="1.3"/>',
           f'<rect x="{x}" y="{y}" width="{w}" height="{head}" rx="4" fill="{LIGHT}" stroke="{GREY}" stroke-width="1.3"/>']
    if stereo:
        out.append(f'<text x="{x + w / 2}" y="{y + 16 * k}" text-anchor="middle" font-size="{12 * k}" fill="{SOFT}">«{stereo}»</text>')
    out.append(f'<text x="{x + w / 2}" y="{y + head - 10 * k}" text-anchor="middle" font-weight="bold" '
               f'font-size="{14 * k}">{esc(name)}</text>')
    for i, a in enumerate(attrs):
        out.append(f'<text x="{x + 10}" y="{y + head + 19 * k + i * lh}" font-size="{f}">{esc(a)}</text>')
    return "\n".join(out), (x, y, w, h)


def compose(owner, part, m_owner="1", m_part="*", ox=None, px=None, f=13):
    """Composition: diamond on the owner's bottom edge, line to the part's top edge."""
    x1 = owner[0] + owner[2] / 2 if ox is None else ox
    y1 = owner[1] + owner[3]
    x2 = part[0] + part[2] / 2 if px is None else px
    y2 = part[1]
    dx, dy = x2 - x1, y2 - y1
    n = (dx * dx + dy * dy) ** 0.5
    ux, uy = dx / n, dy / n
    L, W = 16 * f / 13, 6 * f / 13
    tip, back = (x1, y1), (x1 + ux * L * 2, y1 + uy * L * 2)
    mid = (x1 + ux * L, y1 + uy * L)
    left, right = (mid[0] - uy * W, mid[1] + ux * W), (mid[0] + uy * W, mid[1] - ux * W)
    pts = " ".join(f"{p[0]:.1f},{p[1]:.1f}" for p in (tip, left, back, right))
    side = 1 if dx >= 0 else -1
    return (f'<line x1="{back[0]:.1f}" y1="{back[1]:.1f}" x2="{x2}" y2="{y2}" stroke="{GREY}" stroke-width="1.3"/>'
            f'<polygon points="{pts}" fill="{GREY}" stroke="{GREY}"/>'
            + label(back[0] + 10 * side, back[1] + 6, m_owner, "start" if side > 0 else "end", italic=False, size=f)
            + label(x2 + 8 * side, y2 - 8, m_part, "start" if side > 0 else "end", italic=False, size=f))


parts = []
e_svg, E = klass(470, 10, "Entreprise", ["nom : texte", "slug : texte", "réglages : JSON"])
m_svg, M = klass(40, 200, "MembreEquipe", ["nom : texte", "rôle : Rôle", "mot_de_passe : haché + sel", "actif : booléen"])
c_svg, C = klass(440, 200, "Client", ["nom : texte", "téléphone : texte", "région : texte", "étape : Étape",
                                     "jeton_espace : texte", "commercial : texte", "source : texte",
                                     "prochaine_action : texte", "date_action : date", "dans_l_étape_depuis : date"])
r_svg, R = klass(40, 340, "Rôle", ["responsable", "commercial"], "enumeration")
s_svg, S = klass(820, 170, "Étape", ["contact", "devis_envoyé", "signé", "dossier_complet", "déposé_STEG",
                                    "installé", "payé", "perdu"], "enumeration")
y3 = 560
o_svg, O = klass(10, y3, "Devis", ["facture : JSON", "kwc : réel", "panneaux : entier", "prix : réel",
                                  "subvention : réel", "économies : réel", "retour : réel", "publié : booléen"])
d_svg, Dd = klass(215, y3, "Document", ["type : texte", "envoyé_par : texte", "contrôle : texte", "fichier : chemin"])
g_svg, G = klass(420, y3, "Message", ["expéditeur : texte", "texte : texte", "à_traiter : booléen"])
p_svg, P = klass(615, y3, "Probleme", ["type : texte", "texte : texte", "photo : chemin", "résolu_le : date"])
a_svg, A = klass(800, y3, "Avis", ["étoiles : entier", "texte : texte", "statut : texte"])
t_svg, T = klass(960, y3, "Activite", ["type : texte", "texte : texte", "acteur : texte", "date : date-heure"])
cx0, cw = C[0], C[2]
render("4_classes.png", 1130, 760, "\n".join([
    e_svg, m_svg, c_svg, r_svg, s_svg, o_svg, d_svg, g_svg, p_svg, a_svg, t_svg,
    compose(E, M, ox=E[0] + 30), compose(E, C, ox=E[0] + E[2] - 30),
    *[compose(C, part, "", mult, ox=cx0 + cw * (k + 0.5) / 6) for k, (part, mult) in
      enumerate([(O, "*"), (Dd, "*"), (G, "*"), (P, "*"), (A, "0..1"), (T, "*")])],
    label(cx0 + cw + 8, C[1] + C[3] + 18, "chaque élément appartient à 1 client (composition)", "start", size=12),
    f'<line x1="{M[0] + M[2] / 2}" y1="{M[1] + M[3]}" x2="{R[0] + R[2] / 2}" y2="{R[1]}" stroke="{GREY}" '
    f'stroke-width="1.2" stroke-dasharray="5 4" marker-end="url(#o)"/>',
    f'<line x1="{C[0] + C[2]}" y1="{C[1] + 70}" x2="{S[0]}" y2="{C[1] + 70}" stroke="{GREY}" '
    f'stroke-width="1.2" stroke-dasharray="5 4" marker-end="url(#o)"/>',
    f'<rect x="780" y="10" width="330" height="62" fill="#f4f4f2" stroke="{GREY}"/>',
    f'<text x="792" y="32" font-size="13">Chaque table porte company_id : plusieurs</text>',
    f'<text x="792" y="50" font-size="13">installateurs dans une base. La table technique</text>',
    f'<text x="792" y="66" font-size="13">quota_usage (limites par jour) n\'est pas montrée.</text>',
    f'<line x1="780" y1="40" x2="{E[0] + E[2]}" y2="40" stroke="{GREY}" stroke-dasharray="4 3"/>',
]))


# 4 bis. the same class diagram for a slide: key attributes only, big text, wide layout
F = 19
e_svg, E = klass(560, 10, "Entreprise", ["nom : texte", "réglages : JSON"], f=F)
m_svg, M = klass(170, 225, "MembreEquipe", ["nom : texte", "rôle : Rôle", "actif : booléen"], f=F)
r_svg, R = klass(10, 10, "Rôle", ["responsable", "commercial"], "enumeration", f=F)
c_svg, C = klass(560, 225, "Client", ["nom : texte", "téléphone : texte", "étape : Étape", "jeton_espace : texte",
                                     "commercial : texte"], f=F)
s_svg, S = klass(1040, 120, "Étape", ["contact", "devis_envoyé", "signé", "dossier_complet", "déposé_STEG",
                                     "installé", "payé", "perdu"], "enumeration", f=F)
y3 = 500
kids, x = [], 10
for name, attrs in [("Devis", ["kwc : réel", "prix : réel", "économies : réel", "publié : booléen"]),
                    ("Document", ["type : texte", "contrôle : texte"]),
                    ("Message", ["expéditeur : texte", "texte : texte"]),
                    ("Probleme", ["type : texte", "résolu_le : date"]),
                    ("Avis", ["étoiles : entier", "statut : texte"]),
                    ("Activite", ["type : texte", "date : date-heure"])]:
    svg_k, box_k = klass(x, y3, name, attrs, f=F)
    kids.append((svg_k, box_k))
    x += box_k[2] + 34
cx0, cw = C[0], C[2]
render("4_classes_slide.png", int(x), 730, "\n".join([
    e_svg, m_svg, c_svg, r_svg, s_svg, *[k[0] for k in kids],
    compose(E, M, ox=E[0] + 30, f=17), compose(E, C, ox=E[0] + E[2] - 40, f=17),
    *[compose(C, kb, "", mult, ox=cx0 + cw * (k + 0.5) / 6, f=17) for k, ((_, kb), mult) in
      enumerate(zip(kids, ["*", "*", "*", "*", "0..1", "*"]))],
    f'<line x1="{M[0]}" y1="{M[1] + 50}" x2="{R[0] + R[2] / 2}" y2="{R[1] + R[3]}" stroke="{GREY}" '
    f'stroke-width="1.3" stroke-dasharray="5 4" marker-end="url(#o)"/>',
    f'<line x1="{C[0] + C[2]}" y1="{C[1] + 110}" x2="{S[0]}" y2="{C[1] + 110}" stroke="{GREY}" '
    f'stroke-width="1.3" stroke-dasharray="5 4" marker-end="url(#o)"/>',
]))


# ---------- UML sequence diagram ----------
LANES = [("Commercial", "actor"), ("Écran Devis\n(React)", "p"), ("API\n(FastAPI, api.py)", "p"),
         ("Lecteur de facture\n(ai/bill_reader)", "p"), ("Client IA unique\n(llm/client)", "p"),
         ("Cache\n(empreinte)", "db"), ("API Gemini\n(Google)", "p")]
LX = [55, 215, 385, 565, 750, 915, 1060]
MSG = [  # from, to, text, return?
    (0, 1, "photo de la facture STEG", False),
    (1, 2, "POST /api/offer/read (photo)", False),
    (2, 2, "vérifier la session et la photo", False),
    (2, 3, "read_bill(photo)", False),
    (3, 4, "consignes + photo + schéma JSON", False),
    (4, 4, "réduire la photo", False),
    (4, 5, "déjà lue ?", False),
    "alt",
    (5, 4, "réponse gardée (aucun appel payé)", True),
    "else",
    (4, 6, "HTTPS 443 : photo + consignes + schéma", False),
    (6, 4, "champs en JSON", True),
    (4, 5, "garder la réponse", False),
    "end",
    (4, 3, "champs lus", True),
    (3, 3, "vérifier : facture STEG ? complète ? montants ?", False),
    (3, 2, "champs + alertes", True),
    (2, 1, "200 OK, JSON : champs + alertes", True),
    (1, 0, "champs à relire et corriger", True),
    (0, 1, "valider, choisir une taille", False),
    (1, 2, "POST /api/offers (champs validés)", False),
    (2, 2, "core/offer : tailles, prix, économies", False),
    (2, 1, "200 OK : devis enregistré + PDF", True),
    (1, 0, "devis prêt à envoyer", True),
]


def sequence():
    out, y, n, frame, ys = [], 120, 0, {}, {}
    for i, (name, kind) in enumerate(LANES):
        x = LX[i]
        lines = name.split("\n")
        if kind == "actor":
            out.append(f'<circle cx="{x}" cy="22" r="9" fill="#fff" stroke="{GREY}" stroke-width="1.3"/>'
                       f'<path d="M{x},31 v22 M{x - 14},40 h28 M{x},53 l-11,16 M{x},53 l11,16" stroke="{GREY}" '
                       f'stroke-width="1.3" fill="none"/><text x="{x}" y="88" text-anchor="middle">{lines[0]}</text>')
        elif kind == "db":
            out.append(f'<path d="M{x - 26},22 v38 a26,8 0 0 0 52,0 v-38" fill="#fff" stroke="{GREY}" stroke-width="1.3"/>'
                       f'<ellipse cx="{x}" cy="22" rx="26" ry="8" fill="#fff" stroke="{GREY}" stroke-width="1.3"/>'
                       + "".join(f'<text x="{x}" y="{84 + k * 16}" text-anchor="middle" font-size="13">{esc(t)}</text>'
                                 for k, t in enumerate(lines)))
        else:
            w = max(len(t) for t in lines) * 7.4 + 20
            out.append(f'<rect x="{x - w / 2}" y="40" width="{w}" height="50" rx="6" fill="#fff" stroke="{GREY}" '
                       f'stroke-width="1.3"/>' + "".join(f'<text x="{x}" y="{61 + k * 17}" text-anchor="middle" '
                                                         f'font-size="13.5">{esc(t)}</text>' for k, t in enumerate(lines)))
    body = []
    for m in MSG:
        if m == "alt":
            frame["top"] = y - 22
            y += 26
            continue
        if m == "else":
            frame["else"] = y - 18
            y += 26
            continue
        if m == "end":
            frame["bottom"] = y - 14
            y += 10
            continue
        a, b, text, ret = m
        n += 1
        ys[n] = y
        xa, xb = LX[a], LX[b]
        tag = f'<tspan font-weight="bold">{n}</tspan>  {esc(text)}'
        if a == b:
            body.append(f'<path d="M{xa + 5},{y} h40 v16 h-40" fill="none" stroke="{GREY}" stroke-width="1.3" '
                        f'marker-end="url(#a)"/><text x="{xa + 10}" y="{y - 6}" font-size="13.5" {HALO}>{tag}</text>')
            y += 46
            continue
        dash = ' stroke-dasharray="5 4"' if ret else ""
        mk = "o" if ret else "a"
        tx = min(xa, xb) + 12
        body.append(f'<line x1="{xa + (5 if xb > xa else -5)}" y1="{y}" x2="{xb + (-5 if xb > xa else 5)}" y2="{y}" '
                    f'stroke="{GREY}" stroke-width="1.3"{dash} marker-end="url(#{mk})"/>'
                    f'<text x="{tx}" y="{y - 6}" font-size="13.5" {HALO}>{tag}</text>')
        y += 36
    end = y + 10
    for x in LX:
        out.append(f'<line x1="{x}" y1="{100}" x2="{x}" y2="{end}" stroke="{GREY}" stroke-width="1" stroke-dasharray="4 4"/>')
    # activation bars of the API and the bill reader while they work
    for x, (y0, y1) in [(LX[2], (ys[2], ys[15])), (LX[3], (ys[4], ys[14])), (LX[2], (ys[18], ys[20]))]:
        out.append(f'<rect x="{x - 5}" y="{y0}" width="10" height="{y1 - y0}" fill="#fff" stroke="{GREY}" stroke-width="1.1"/>')
    fx0, fx1 = LX[4] - 30, LX[6] + 60
    out.append(f'<rect x="{fx0}" y="{frame["top"]}" width="{fx1 - fx0}" height="{frame["bottom"] - frame["top"]}" '
               f'fill="none" stroke="{GREY}" stroke-width="1.3"/>'
               f'<path d="M{fx0},{frame["top"] + 20} h36 l8,-8 v-12" fill="#f4f4f2" stroke="{GREY}" stroke-width="1.3"/>'
               f'<text x="{fx0 + 8}" y="{frame["top"] + 15}" font-weight="bold" font-size="13">alt</text>'
               f'<text x="{fx0 + 54}" y="{frame["top"] + 15}" font-size="13" font-weight="bold">[facture déjà lue]</text>'
               f'<line x1="{fx0}" y1="{frame["else"]}" x2="{fx1}" y2="{frame["else"]}" stroke="{GREY}" stroke-dasharray="6 4"/>'
               f'<text x="{fx0 + 8}" y="{frame["else"] + 15}" font-size="13" font-weight="bold">[nouvelle facture]</text>')
    return "\n".join(out + body), end + 10


seq, seq_h = sequence()
render("5_sequence_facture.png", 1140, int(seq_h), seq)

# 7. code layers: the screens show, the API checks, the logic calculates, the data layer stores (not UML)
render("7_couches.png", 900, 520, "\n".join([
    group(10, 10, 880, 110, "Écrans : ce que l'on voit"),
    box(30, 45, 400, 60, ["web/src/ (React)", "CRM et espace client"], "comp"),
    box(470, 45, 400, 60, ["website/ (Tornado)", "site public de l'installateur"], "comp"),
    group(10, 135, 880, 95, "API : qui appelle, avec quels droits"),
    box(30, 168, 840, 50, ["api.py (FastAPI) : sessions, droits, quotas, contrôle des fichiers, réponses JSON"], "comp"),
    group(10, 245, 880, 120, "Logique : ce que l'on calcule"),
    box(30, 280, 260, 70, ["core/", "étapes, devis, tarifs, PROSOL"], "comp"),
    box(320, 280, 260, 70, ["ai/", "lecture de facture et du toit,", "contrôle des papiers"], "comp"),
    box(610, 280, 260, 70, ["output/", "PDF, messages WhatsApp"], "comp"),
    group(10, 380, 880, 130, "Données et services"),
    box(30, 415, 260, 80, ["db/", "seule porte vers la base"]),
    box(320, 415, 260, 80, ["llm/", "seule porte vers l'IA :", "cache, limites"]),
    box(610, 415, 260, 80, ["data/*.json", "tarifs et règles", "avec leur source"]),
]))
