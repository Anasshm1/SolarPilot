// Builds the SolarPilot report (.docx) in the layout of the reference ENISo report: Times 12, 3 cm margins,
// booktabs tables, captions under figures and tables, numbered references.
// Usage: node build_docx.js <repo dir> <out.docx>   (needs docx@9.5.1; then word_finish.ps1 fills the table of contents and exports the PDF)
const fs = require("fs");
const path = require("path");
const {
  Document, Packer, Paragraph, TextRun, HeadingLevel, AlignmentType, ImageRun, Table, TableRow, TableCell,
  WidthType, BorderStyle, TableOfContents, Footer, PageNumber, LevelFormat, TabStopType, ExternalHyperlink,
  TableBorders, TableLayoutType,
} = require("docx");

const REPO = process.argv[2];
const OUT = process.argv[3];
const HERE = __dirname;
const FIG = (n) => path.join(HERE, "figures", n);
const UML = (n) => path.join(HERE, "uml", n);
const TEXT_W = 8504;                       // A4 minus 2 x 3 cm, in DXA, as in the reference report
const NBSP = " ";

// ---------- sources, numbered by first citation: write [[key]] or [[key1, key2]] in any text ----------
const SOURCES = {
  anme_prosol: ["ANME, PROSOL Elec Économique, anme.tn, consulté en décembre 2026.", "https://www.anme.tn/fr/project/prosol-elec-economique"],
  managers: ["Managers, bilan de PROSOL Elec selon l'ANME, managers.tn, 19/08/2026.", "https://managers.tn/2026/08/19/prosol-elec-2026-les-entreprises-passent-elles-a-letape-concrete/"],
  economiste: ["L'Économiste Maghrébin, crédits PROSOL à 3 % sur 10 ans, 31/07/2026.", "https://www.leconomistemaghrebin.com/2026/07/31/credits-3-10-ans-permettre-tunisiens-passer-solaire/"],
  wmc_450: ["WebManagerCenter, PROSOL Elec et son financement 2026-2028, 22/04/2026.", "https://www.webmanagercenter.com/2026/04/22/565294/energie-solaire-en-tunisie-450-mw-installes-sur-les-toits-des-menages-via-prosol-elec/"],
  steg: ["STEG, Manuel des procédures PROSOL Elec Économique, steg.com.tn, 01/10/2025.", "https://www.steg.com.tn/system/files/pdf/Manuel_des_procedures_homologation_kit%20_PV.pdf"],
  wmc_chambre: ["WebManagerCenter, demandes de la chambre nationale du photovoltaïque, 29/07/2026.", "https://www.webmanagercenter.com/2026/07/29/570742/photovoltaique-la-chambre-nationale-reclame-un-cadre-fiscal-plus-favorable-et-des-procedures-simplifiees/"],
  anme_2026: ["ANME, liste des installateurs PV éligibles en basse tension, anme.tn, 24/06/2026.", "https://anme.tn/sites/default/files/2026-07/liste-des-societes-installatrices-eligibles-a-la-realisation-des-installations-photovoltaiques-pour-la-basse-tension-bt-2.pdf"],
  anme_2025: ["ANME, liste des installateurs PV éligibles en basse tension, anme.tn, 30/12/2025.", "https://www.anme.tn/sites/default/files/2025-12/liste-des-societes-installatrices-eligibles-a-la-realisation-des-installations-pv-raccordees-au-reseau-bt.pdf"],
  icoll: ["iColl, CRM photovoltaïque, icoll.fr, consulté en décembre 2026.", "https://www.icoll.fr/crm-photovoltaique"],
  opensolar: ["OpenSolar, lancement d'OS 3.0, opensolar.com, consulté en décembre 2026.", "https://www.opensolar.com/post/news/opensolar-launches-os-3-0-the-worlds-first-free-ai-powered-solar-operating-system/"],
  reonic: ["The Next Web, série B de Reonic (40 M$), thenextweb.com, décembre 2026.", "https://thenextweb.com/news/reonic-40m-series-b-ai-installers"],
  heliopt: ["Heliopt, site de l'éditeur, heliopt.com, consulté en décembre 2026.", "https://heliopt.com/"],
  pvospro: ["PVOS Pro, site de l'éditeur, pvospro.com, consulté en décembre 2026.", "https://pvospro.com/"],
  odoo: ["ERP Research, prix d'Odoo, erpresearch.com, consulté en décembre 2026.", "https://www.erpresearch.com/pricing/odoo"],
  wmc_batteries: ["WebManagerCenter, la STEG autorise les batteries de stockage, 23/07/2026.", "https://www.webmanagercenter.com/2026/07/23/570507/photovoltaique-residentiel-la-steg-autorise-enfin-linstallation-de-batteries-de-stockage/"],
  loi: ["BK Associés, présentation de la loi n° 2016-48 sur les banques, août 2016.", "https://bkassocies.tn/wp-content/uploads/2018/06/Newsletter-Ao%C3%BBt-2016-Pr%C3%A9sentation-et-commentaires-de-la-loi-n%C2%B0-2016-48-en-date-du-16-Juillet-2016-bkassocies.pdf"],
  protunisie: ["Mosaïque FM, ProTunisie et les professionnels du solaire, mosaiquefm.net.", "https://www.mosaiquefm.net/fr/communiques-de-presse-tunisie/1521267/protunisie-facilite-l-acces-aux-professionnels-du-solaire"],
};
const citeOrder = [];
function cite(s) {
  return s.replace(/ ?\[\[([a-z0-9_, ]+)\]\]/g, (_, keys) => {
    const nums = keys.split(",").map((k) => k.trim()).map((k) => {
      if (!SOURCES[k]) throw new Error(`unknown source ${k}`);
      if (!citeOrder.includes(k)) citeOrder.push(k);
      return citeOrder.indexOf(k) + 1;
    }).sort((a, b) => a - b);
    const parts = [];                      // 9, 10, 11 -> 9–11
    for (let i = 0; i < nums.length;) {
      let j = i;
      while (j + 1 < nums.length && nums[j + 1] === nums[j] + 1) j++;
      parts.push(j - i >= 2 ? `${nums[i]}–${nums[j]}` : nums.slice(i, j + 1).join(", "));
      i = j + 1;
    }
    return `${NBSP}[${parts.join(", ")}]`;
  });
}
const uncited = (s) => s.replace(/ ?\[\[[^\]]+\]\]/g, "");

// ---------- French typography: no line break before : ; ? ! % » or inside numbers and units ----------
function typo(s) {
  return cite(s)
    .replace(/ ([:;?!»%])/g, `${NBSP}$1`)
    .replace(/« /g, `«${NBSP}`)
    .replace(/(\d) (\d{3})(?!\d)/g, `$1${NBSP}$2`)
    .replace(/(\d) (\d{3})(?!\d)/g, `$1${NBSP}$2`)
    .replace(/(\d) (DT|MW|kWh|kWc|Ko|s|h|\$|€|ans|mois|jours)(?!\w)/g, `$1${NBSP}$2`);
}

// "**bold**" inside a string -> bold runs
function boldRuns(text, base = {}) {
  const out = [];
  typo(text).split(/(\*\*[^*]+\*\*)/).forEach((chunk) => {
    if (!chunk) return;
    if (chunk.startsWith("**")) out.push(new TextRun({ text: chunk.slice(2, -2), ...base, bold: true }));
    else out.push(new TextRun({ text: chunk, ...base }));
  });
  return out;
}

const BODY = { alignment: AlignmentType.JUSTIFIED, spacing: { after: 100, line: 288 } };
const P = (text, opts = {}) => new Paragraph({ children: boldRuns(text), ...BODY, ...opts });
const KEY = (text) => new Paragraph({ children: boldRuns(text, { bold: true }), ...BODY });
const BUL = (items) => items.map((t) => new Paragraph({ numbering: { reference: "dash", level: 0 }, children: boldRuns(t),
  alignment: AlignmentType.JUSTIFIED, spacing: { after: 60, line: 276 } }));
const TITLE = (text, newPage = true, before = 0) => new Paragraph({ pageBreakBefore: newPage, spacing: { before, after: 300 },
  children: [new TextRun({ text, bold: true, size: 44 })] });

// ---------- headings; figures and tables are numbered per chapter (introduction = 0, annexes = A, B, C) ----------
let chap = "0", figNo = 0, tabNo = 0;
function H1(text, { label = null, newPage = true } = {}) {
  if (label !== null) { chap = label; figNo = 0; tabNo = 0; }
  return new Paragraph({ heading: HeadingLevel.HEADING_1, pageBreakBefore: newPage, children: [new TextRun(typo(text))] });
}
const H2 = (text) => new Paragraph({ heading: HeadingLevel.HEADING_2, children: [new TextRun(typo(text))] });
const caption = (text) => new Paragraph({ alignment: AlignmentType.CENTER, indent: { left: 400, right: 400 }, spacing: { before: 80, after: 200 },
  children: [new TextRun({ text: typo(text), italics: true, size: 20 })] });

function pngSize(file) {
  const b = fs.readFileSync(file);
  return { w: b.readUInt32BE(16), h: b.readUInt32BE(20) };
}
function figure(file, widthCm, text, maxHeightCm = 22) {
  const { w, h } = pngSize(file);
  let wc = Math.min(widthCm, 15), hc = wc * h / w;
  if (hc > maxHeightCm) { hc = maxHeightCm; wc = hc * w / h; }
  const px = (cm) => Math.round(cm / 2.54 * 96);
  figNo += 1;
  const label = `Figure ${chap}.${figNo}`;
  return [
    new Paragraph({ alignment: AlignmentType.CENTER, keepNext: true, spacing: { before: 200, after: 0 },
      children: [new ImageRun({ type: "png", data: fs.readFileSync(file), transformation: { width: px(wc), height: px(hc) },
        altText: { title: label, description: uncited(text), name: path.basename(file) } })] }),
    caption(`${label} – ${text}`),
  ];
}

// booktabs table: thick rule above, thin rule under the header, thick rule at the end, no vertical lines
const RULE = (size) => ({ style: BorderStyle.SINGLE, size, color: "000000" });
const NIL = { style: BorderStyle.NIL, size: 0, color: "auto" };
function cell(text, width, { header = false, last = false, bold = false, keep = true } = {}) {
  const lines = Array.isArray(text) ? text : [text];
  return new TableCell({
    width: { size: width, type: WidthType.DXA },
    borders: { top: header ? RULE(12) : NIL, bottom: header ? RULE(6) : last ? RULE(12) : NIL, left: NIL, right: NIL },
    margins: { left: 80, right: 80, top: 0, bottom: 0 },
    children: lines.map((l) => new Paragraph({ keepNext: keep || header || last, keepLines: true, spacing: { before: 40, after: 40 },
      children: boldRuns(l, { size: 20, bold: header || bold }) })),
  });
}
function table(headers, rows, widthsCm, text, { firstBold = true, keep = true } = {}) {
  const total = widthsCm.reduce((a, b) => a + b, 0);
  const widths = widthsCm.map((c) => Math.round(c / total * TEXT_W));
  widths[widths.length - 1] += TEXT_W - widths.reduce((a, b) => a + b, 0);
  tabNo += 1;
  return [
    new Table({
      width: { size: TEXT_W, type: WidthType.DXA }, columnWidths: widths, alignment: AlignmentType.CENTER,
      layout: TableLayoutType.FIXED, borders: TableBorders.NONE,
      rows: [
        new TableRow({ tableHeader: true, cantSplit: true, children: headers.map((h, i) => cell(h, widths[i], { header: true })) }),
        ...rows.map((r, k) => new TableRow({ cantSplit: true,
          children: r.map((c, i) => cell(c, widths[i], { last: k === rows.length - 1, bold: firstBold && i === 0, keep })) })),
      ],
    }),
    caption(`Tableau ${chap}.${tabNo} – ${text}`),
  ];
}

// ---------- data computed here so the text and the tables agree ----------
const price = 0.6 * 79 + 0.3 * 39 + 0.1 * 30;                       // 62.1 DT average
const newClients = [0, 0, 2, 2, 2, 2, 3, 3, 3, 3, 3, 3];
const monthNames = ["déc. 2026", "janv. 2027", "févr. 2027", "mars 2027", "avr. 2027", "mai 2027", "juin 2027", "juil. 2027", "août 2027", "sept. 2027", "oct. 2027", "nov. 2027"];
const money = (x) => { const r = Math.round(x); return (r < 0 ? "−" : "") + String(Math.abs(r)).replace(/\B(?=(\d{3})+(?!\d))/g, NBSP); };
let active = 0, cash = 0, revenue = 0, lowest = 0;
const cashRows = newClients.map((n, i) => {
  active = active * 0.95 + n;
  const rev = active * price, cost = 600 + 2 * active + (i === 0 ? 1000 : 0);
  cash += rev - cost; revenue += rev; lowest = Math.min(lowest, cash);
  return [monthNames[i], String(n), active.toFixed(1).replace(".", ","), money(rev), money(cost), money(rev - cost), money(cash)];
});
// must match finance/year1.py and the numbers written in chapter 2
if (Math.round(revenue) !== 7103 || Math.round(cash) !== -1326 || Math.round(lowest) !== -3457) throw new Error(`finance mismatch ${revenue} ${cash} ${lowest}`);

const rules = [];
(function walk(x) {
  if (Array.isArray(x)) return x.forEach(walk);
  if (x && typeof x === "object") {
    if (x.rule) rules.push([x.rule, x.status || "", (x.source || "") + (x.checked_on ? ` (vérifié le ${x.checked_on.split("-").reverse().join("/")})` : "")]);
    Object.values(x).forEach(walk);
  }
})(JSON.parse(fs.readFileSync(path.join(REPO, "data", "prosol.json"), "utf8")));

// ---------- cover, as in the reference report ----------
const centered = (text, run, spacing) => new Paragraph({ alignment: AlignmentType.CENTER, spacing, children: [new TextRun({ text: typo(text), ...run })] });
const rule = (size, after, indent) => new Paragraph({ border: { bottom: { style: BorderStyle.SINGLE, size, color: "000000", space: 1 } },
  spacing: { after }, indent, children: [] });
const cover = [
  centered("Université de Sousse", { bold: true, size: 30 }, { before: 200, after: 120 }),
  rule(4, 240, { left: 1200, right: 1200 }),
  centered("École Nationale d'Ingénieurs de Sousse", { bold: true, size: 30 }, { after: 360 }),
  new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 480 }, children: [new ImageRun({ type: "png", data: fs.readFileSync(FIG("eniso_logo.png")),
    transformation: { width: 150, height: 160 }, altText: { title: "ENISo", description: "Logo de l'École Nationale d'Ingénieurs de Sousse", name: "eniso_logo.png" } })] }),
  centered("Étude business et réalisation technique", { smallCaps: true, size: 28 }, { after: 120 }),
  centered("Rapport de projet", { smallCaps: true, size: 28 }, { after: 300 }),
  rule(18, 200),
  centered("SOLARPILOT : LE CRM DES", { bold: true, size: 36 }, { after: 60 }),
  centered("INSTALLATEURS SOLAIRES EN TUNISIE", { bold: true, size: 36 }, { after: 120 }),
  rule(18, 900),
  centered("Réalisé par :", { italics: true, size: 26 }, { after: 160 }),
  centered("HAMDI ANAS", { bold: true, size: 26 }, { after: 1400 }),
  centered("Année universitaire : 2026/2027", {}, { after: 0 }),
];

const front = [
  TITLE("Résumé"),
  P("En Tunisie, le programme PROSOL Elec aide les familles à poser des panneaux solaires sur leur toit. Chaque projet passe par un installateur, qui suit un long dossier : devis, papiers, banque, STEG. Pendant ce temps, il n'est pas payé, et un dossier oublié lui coûte un client ou de l'argent."),
  P("SolarPilot est un CRM pensé pour ce métier. Il réunit trois parties autour d'une seule base : un site web qui attire les clients, un CRM qui suit chaque dossier, et un espace client où la famille suit son projet sur son téléphone. Une IA lit la photo de la facture STEG pour préparer le devis : sur un petit banc d'essai, elle a lu correctement 97 % des champs. Elle estime aussi, sur une photo 360° du toit, combien de panneaux il peut porter ; l'installateur valide ce nombre."),
  P("Le rapport présente le marché, la concurrence, le modèle d'affaires et les finances, puis l'architecture (une API FastAPI et des écrans React), le réseau, la sécurité et un test de charge réel : avec un seul processus, 100 utilisateurs très actifs ont leur écran en moins d'une seconde."),
  P("**Mots-clés :** CRM, PROSOL Elec, énergie solaire, intelligence artificielle, FastAPI, React, Nginx, Docker, sécurité."),
  TITLE("Abstract", false, 360),
  P("In Tunisia, the PROSOL Elec programme helps families install solar panels on their roofs. Every project goes through an installer, who follows a long file: quote, documents, bank, STEG. Meanwhile the installer is not paid, and a forgotten file costs a customer or money."),
  P("SolarPilot is a CRM built for this trade. It joins three parts around one database: a website that brings customers, a CRM that tracks every file, and a customer space where the family follows its project on a phone. An AI reads the photo of the STEG bill to prepare the quote: on a small benchmark, it read 97% of the fields correctly. It also estimates, from a 360° photo of the roof, how many panels the roof can hold; the installer validates this number."),
  P("The report covers the market, the competition, the business model and the finances, then the architecture (a FastAPI API and React screens), the network, security and a real load test: with a single process, 100 very active users get their screen in under one second."),
  P("**Keywords:** CRM, PROSOL Elec, solar energy, artificial intelligence, FastAPI, React, Nginx, Docker, security."),
  TITLE("Sommaire"),
  new TableOfContents("Sommaire", { hyperlink: true, headingStyleRange: "1-1" }),
];

// ---------- content ----------
const intro = [
  H1("Introduction", { label: "0", newPage: false }),
  KEY("Le problème de l'installateur n'est pas le toit, c'est le suivi."),
  H2("Le contexte"),
  P("La Tunisie encourage l'énergie solaire sur les toits. Avec le programme PROSOL Elec, une famille pose des panneaux grâce à une subvention et à un crédit qu'elle rembourse sur sa facture STEG [[anme_prosol]]. Selon l'ANME, PROSOL Elec a déjà équipé environ 90 000 familles, pour environ 300 MW (août 2026) [[managers]]. PROSOL Elec Économique vise encore environ 65 000 ménages [[economiste]], et un financement d'environ un milliard de dinars est prévu entre 2026 et 2028 [[wmc_450]]. Chaque projet passe par un installateur agréé par l'ANME."),
  H2("La problématique"),
  P("Un dossier PROSOL passe par plusieurs étapes : le devis, les papiers du client, la banque, la pose, puis la mise en service par la STEG. Selon le manuel de la STEG, la pose et la mise en service seules peuvent prendre jusqu'à 60 jours ouvrables. Pendant ce temps, l'installateur n'est pas payé : la banque ne lui verse l'argent qu'après la mise en service. Il a même déjà payé 107,100 DT de frais pour chaque dossier [[steg]]."),
  P("Un installateur actif suit souvent plusieurs dizaines de dossiers en même temps, avec un fichier Excel, des groupes WhatsApp et du papier. Il est alors facile d'oublier une pièce ou une étape."),
  P("Quand un dossier est en retard, le client n'a pas de nouvelles. Il s'inquiète, il appelle, et parfois il annule ou va chez un concurrent. L'installateur perd alors un client, et souvent aussi les voisins que ce client aurait pu lui envoyer."),
  P("Quand un dossier est bloqué, l'argent de l'installateur est bloqué aussi. Il a déjà payé des frais et du matériel, mais il attend toujours d'être payé."),
  P("Enfin, certaines personnes intéressées ne sont jamais rappelées : un message sur le site, un appel, un voisin qui a donné un numéro. Personne ne note la relance, et la vente est perdue avant même le devis."),
  P("Le problème de l'installateur n'est donc pas son travail sur le toit. C'est le suivi : sans un outil simple, il perd des clients, de l'argent et des ventes. La chambre nationale du secteur demande d'ailleurs de « réduire les délais de traitement des dossiers » (juillet 2026) [[wmc_chambre]]."),
  H2("L'objectif et le plan du rapport"),
  P("**SolarPilot est le CRM des installateurs solaires.** Il relie trois parties autour d'une seule base de données : un site web qui attire les clients, un CRM qui suit chaque dossier, et un espace client qui rassure la famille."),
  P("Les chapitres 1 et 2 forment l'étude business : le marché, la concurrence, le modèle d'affaires et les finances. Les chapitres 3 à 5 forment la partie technique : l'architecture et le réseau, l'intelligence artificielle, puis la sécurité et la montée en charge. La conclusion fait le bilan et présente la suite."),
];

const ch1 = [
  H1("1. Le marché et la concurrence", { label: "1" }),
  KEY("Le marché est grand et encadré. Deux outils tunisiens existent, mais aucun ne relie l'installateur à son client final."),
  H2("Le marché et nos clients"),
  P("Les chiffres publics montrent un marché actif et encadré : environ 90 000 familles déjà équipées par PROSOL Elec, et environ 65 000 ménages encore visés par PROSOL Économique [[managers, economiste]]."),
  P("L'ANME publie la liste des installateurs éligibles. Nous l'avons comptée : **678 entreprises** dans la liste du 24/06/2026 [[anme_2026]], contre 571 dans celle du 30/12/2025 [[anme_2025]]. Le nombre d'installateurs grandit donc vite."),
  P("Ce qu'il faut retenir : il y a beaucoup de dossiers PROSOL en cours, et chaque dossier doit être suivi par un installateur. Ces installateurs sont nos clients. En moyenne, un installateur pose 1 à 2 installations par mois (estimation : environ 11 000 à 12 000 installations par an pour 678 entreprises). L'activité est sans doute très inégale d'une entreprise à l'autre : c'est pourquoi nos prix suivent la taille de l'installateur (chapitre 2)."),
  P("Après nos recherches sur le secteur, nous distinguons trois types d'installateurs. Nous les vérifierons par des entretiens pendant les premiers essais."),
  P("**L'installateur organisé mais débordé.** Son entreprise compte 8 à 20 personnes, dont des commerciaux, et suit 20 à 40 dossiers en même temps. Il a souvent essayé un outil comme Odoo, puis l'a abandonné, car c'était trop compliqué. Le gérant passe son temps à demander à chacun où en est chaque dossier. **C'est notre cible principale** : il a le problème et il peut payer."),
  P("**Le jeune installateur qui veut grandir.** Environ 6 personnes. Il veut des devis propres et une image sérieuse face au client. Il a peu de dossiers pour l'instant, mais il est ouvert aux nouveaux outils. **C'est un bon candidat pour les premiers essais gratuits**, en échange d'un témoignage."),
  P("**Le petit installateur.** 3 à 6 personnes, et le gérant vend lui-même. Ses vrais soucis sont ailleurs : le prix du matériel et la concurrence sur les prix. **Il n'est pas notre cible au départ.** Une offre payée au dossier pourra l'intéresser."),
  H2("La concurrence"),
  P("Nous avons cherché les outils qu'un installateur tunisien peut utiliser (recherche web, décembre 2026). Ils forment quatre familles : les outils de tous les jours (Excel, WhatsApp, papier), les CRM généraux (Odoo, Bitrix24), les CRM solaires étrangers (iColl en France [[icoll]], Reonic en Allemagne) et les outils de conception (OpenSolar, PVsyst). En Tunisie, deux logiciels existent aussi : Heliopt et PVOS Pro."),
  P("Les grands outils étrangers, comme OpenSolar (plus de 25 000 installateurs) [[opensolar]] et Reonic (environ 4 500 clients) [[reonic]], sont puissants. Mais ils sont faits pour d'autres pays : ils ne connaissent ni PROSOL ni la STEG. Les deux outils tunisiens, eux, connaissent PROSOL : Heliopt suit les dépôts STEG et ANME [[heliopt]], et PVOS Pro prépare le dossier technique STEG [[pvospro]]. Tous les deux aident l'installateur dans son bureau."),
  P("SolarPilot fait un autre choix : **relier l'installateur et son client final**. Il est le seul à proposer, prêts pour PROSOL :"),
  ...BUL(["un **espace client**, où le client suit son dossier sans appeler ;",
    "la **lecture d'une photo de facture STEG**, pour préparer le devis vite ;",
    "un **site pour l'installateur**, dont les contacts arrivent directement dans le CRM."]),
  ...figure(FIG("fonctions.png"), 15, "Les fonctions annoncées par chaque outil, selon les pages des éditeurs (décembre 2026, non vérifiées par un essai) [[heliopt, pvospro, icoll, reonic, opensolar, odoo]]"),
  P("Il est aussi pensé pour le téléphone, et assez simple pour qu'une équipe le garde, là où Odoo est souvent abandonné. SolarPilot a aussi des faiblesses : il n'a pas de conception 3D du toit, que quatre concurrents proposent (seulement une estimation du toit par l'IA, sur une photo 360°), et il n'a pas encore de clients. Notre force doit donc être la simplicité et le suivi du client, pas le nombre de fonctions."),
  H2("Notre place"),
  KEY("SolarPilot est le seul outil tunisien qui relie l'installateur et son client final pendant tout le dossier PROSOL, de la facture STEG à la mise en service."),
];

const ch2 = [
  H1("2. Le modèle d'affaires et les finances", { label: "2" }),
  KEY("SolarPilot gagne de l'argent en trois temps. Nos chiffres ne comptent que le premier."),
  H2("Comment SolarPilot gagne de l'argent"),
  P("**Aujourd'hui : l'abonnement.** L'installateur paie chaque mois. Le prix dépend du nombre de dossiers qu'il suit. Les très petits installateurs paient seulement quand un client accepte un devis dans son espace."),
  P("**Plus tard : les services après la pose.** Après l'installation, SolarPilot aide l'installateur à proposer de nouveaux services à ses anciens clients : une batterie (autorisée par la STEG depuis juillet 2026) [[wmc_batteries]] ou l'entretien. L'installateur paie ce service en plus."),
  P("**Un jour : être payé plus vite.** Grâce au suivi des dossiers, une banque partenaire pourrait avancer son argent à l'installateur. Avancer de l'argent est une opération de banque (loi n° 2016-48) [[loi]] : SolarPilot ne peut le faire qu'avec un partenaire, après avoir réuni des preuves."),
  P("Une règle pour les trois : les clients de l'installateur restent les siens. SolarPilot ne vend jamais ses données."),
  ...figure(FIG("trois_temps.png"), 14, "Les trois temps du modèle d'affaires"),
  ...table(["Formule", "Pour qui", "Prix hors taxes"], [
    ["Au dossier", "Le petit installateur", "0 DT par mois, plus 15 DT par devis accepté dans l'espace client"],
    ["Essentiel", "Jusqu'à 10 dossiers en cours", "39 DT par mois"],
    ["Pro", "Plus de 10 dossiers en cours, toute l'équipe", "79 DT par mois"],
  ], [3.2, 6.2, 7.2], "Les formules d'abonnement"),
  P("Payer à l'année coûte 10 mois au lieu de 12. L'essai est gratuit pendant 30 jours, et le premier mois payé est remboursé sur simple demande. À partir de 3 devis acceptés par mois, la formule Essentiel coûte moins cher que la formule au dossier : l'installateur qui grandit passe naturellement à l'abonnement."),
  ...figure(FIG("prix.png"), 15, "Prix par mois pour une équipe de 10 personnes (1 $ ≈ 2,9 DT ; prix d'Heliopt, PVOS Pro et iColl non publiés) [[odoo, opensolar]]"),
  P("Pour une équipe de 10 personnes, SolarPilot Pro coûte environ onze fois moins qu'Odoo Standard [[odoo]]. OpenSolar est gratuit, mais il sert à concevoir l'installation, pas à suivre le dossier PROSOL."),
  H2("Qui paie qui"),
  P("L'installateur est payé de trois côtés : le client paie sa part du prix, la banque verse le crédit et le Fonds de transition énergétique verse la subvention. La banque ne paie l'installateur qu'après la mise en service : c'est pourquoi le suivi du dossier compte autant. L'installateur, lui, paie SolarPilot. **SolarPilot ne touche jamais l'argent du client final** : il vend un outil, pas un financement."),
  ...figure(UML("8_qui_paie_qui.png"), 9, "Qui paie qui, exemple de PROSOL Elec Économique [[anme_prosol, steg]]"),
  H2("Trouver des clients"),
  P("Nos premiers clients viendront de la liste publique de l'ANME. Nous contactons les installateurs de cette liste, puis nous leur montrons l'outil en 10 minutes sur une de leurs propres factures. S'ils sont intéressés, ils commencent un essai gratuit de 30 jours, avec une mise en route d'une heure, et nous importons leur fichier Excel pour eux. Les posts sur Facebook et LinkedIn, le parrainage entre installateurs et la plateforme ProTunisie (35 installateurs partenaires) [[protunisie]] complètent ces contacts directs."),
  P("Notre objectif chaque mois : **40 contacts, 8 démonstrations, 4 essais et 2 à 3 nouveaux clients.**"),
  H2("Est-ce rentable ?"),
  P("SolarPilot coûte environ 600 DT par mois sans salaire : hébergement, publicité, déplacements, comptable, téléphone. Chaque client coûte en plus environ 2 DT par mois. Le coût de l'IA est mesuré : moins de 0,01 DT par facture lue. Nous comptons aussi 1 000 DT pour créer l'entreprise, et 5 % de clients qui partent chaque mois."),
  ...table(["Indicateur", "Valeur"], [
    ["Prix moyen (60 % Pro, 30 % Essentiel, 10 % au dossier)", "62 DT par mois"],
    ["Clients pour couvrir les coûts", "10 (35 pour verser aussi un salaire)"],
    ["Nouveaux clients la première année", "26 (21 encore actifs en fin d'année)"],
    ["Chiffre d'affaires de la première année", "7 103 DT"],
    ["Résultat de la première année", "−1 326 DT"],
    ["Point le plus bas de la trésorerie", "−3 457 DT"],
    ["Argent nécessaire pour démarrer", "environ 4 000 DT"],
  ], [10.0, 6.6], "Les chiffres clés de la première année (décembre 2026 à novembre 2027)", { firstBold: false }),
  ...figure(FIG("tresorerie.png"), 15, "La trésorerie de la première année (prix moyen de 62 DT par mois)"),
  P("Ce calcul est volontairement prudent : il ne compte que l'abonnement, sans aucun petit installateur en plus. Si les ventes ont un mois de retard, le point le plus bas passe à −4 057 DT : il faut alors un peu plus de temps. Le détail mois par mois est en annexe B."),
  H2("Les risques"),
  ...table(["Risque", "Notre réponse"], [
    ["Les installateurs ne veulent pas payer", "Essai gratuit de 30 jours, formule au dossier sans abonnement, premier mois remboursé"],
    ["L'équipe abandonne l'outil, comme Odoo", "Un écran « Aujourd'hui » simple, une mise en route d'une heure, l'import de l'Excel existant"],
    ["Une fuite des données des familles", "Comptes protégés, liens secrets, limites, sauvegardes (chapitre 5)"],
    ["Heliopt ou PVOS Pro font la même chose", "Avancer vite sur l'espace client et le lien avec la famille, que nous sommes seuls à proposer"],
  ], [6.0, 10.6], "Les quatre risques principaux", { firstBold: false }),
  P("Le 26/11/2026, un retour du marché a montré que le suivi intéresse plus que le devis : le suivi est devenu le cœur du produit, la lecture de facture sa porte d'entrée."),
];

const ch3 = [
  H1("3. Architecture et réseau", { label: "3" }),
  KEY("Trois parties, une seule base : le site attire, le CRM suit, l'espace client rassure."),
  H2("Les trois parties et leurs utilisateurs"),
  P("SolarPilot a trois parties, qui partagent la même base de données :"),
  ...BUL(["le **site de l'installateur**, pour les visiteurs : il présente l'entreprise et reçoit les demandes de rappel ;",
    "le **CRM**, pour l'équipe : il montre le travail du jour et suit chaque dossier ;",
    "l'**espace client**, pour la famille : elle suit son dossier et envoie ses papiers depuis son téléphone, grâce à un lien secret."]),
  P("Le diagramme de cas d'utilisation montre qui fait quoi. Le responsable a tous les droits du commercial, plus la gestion de l'équipe et des réglages. L'IA de Google est un acteur secondaire : elle lit les factures STEG et les photos 360° du toit (chapitre 4). Faire un devis inclut toujours la lecture de la facture (« include ») ; l'estimation du toit est facultative (« extend »)."),
  ...figure(FIG("cas_utilisation.png"), 15, "Diagramme de cas d'utilisation"),
  ...figure(FIG("ecrans.png"), 15, "Les trois écrans, sur les données de démonstration (entreprise et clients fictifs)"),
  H2("Le cycle de vie d'un dossier"),
  P("Chaque client avance en sept étapes, du premier contact au paiement de l'installateur. À chaque étape, SolarPilot sait qui doit agir : l'installateur, le client ou la STEG. C'est ce qui permet d'afficher les retards et la prochaine action, à l'équipe comme au client. Un dossier peut être perdu à tout moment ; la raison est notée pour comprendre les ventes manquées."),
  ...figure(UML("2_etats_dossier.png"), 15, "Diagramme d'états d'un dossier"),
  H2("L'organisation du code"),
  P("Le code est rangé en quatre couches : les écrans affichent, l'API contrôle qui appelle et avec quels droits, la logique calcule, les données sont stockées. Trois règles le gardent simple :"),
  ...BUL(["un écran ne calcule jamais rien : il appelle l'API, qui répond en JSON ;",
    "l'IA passe toujours par un seul module (llm/) : on peut changer de fournisseur sans toucher au reste ;",
    "les tarifs STEG et les règles PROSOL sont dans des fichiers à part (data/*.json), avec leurs sources : on les met à jour sans toucher au code."]),
  ...figure(UML("7_couches.png"), 13, "Les quatre couches du code"),
  H2("Les écrans et l'API"),
  P("Les écrans du CRM et de l'espace client sont écrits en React 18. Vite les construit une fois en fichiers statiques (web/dist). L'API est écrite avec FastAPI : 55 routes sous /api, qui contrôlent la session, les droits et les quotas, puis renvoient du JSON. Le même serveur sert l'API et les écrans construits, sur un seul port : les anciens liens WhatsApp de l'espace client (/Client?t=…) fonctionnent toujours."),
  P("**Pourquoi nous avons quitté Streamlit.** La première version utilisait Streamlit. Chaque navigateur gardait une connexion WebSocket ouverte, et le serveur gardait l'état de chaque écran en mémoire. Au test de charge, une seule copie dépassait déjà 1,8 s à 25 utilisateurs. Les écrans étaient aussi difficiles à adapter au téléphone. Dans la v2, le serveur ne renvoie que des données et le navigateur dessine l'écran. Les calculs, la base et l'IA n'ont pas changé : seule la couche des écrans a été réécrite."),
  H2("Le réseau aujourd'hui"),
  P("Aujourd'hui, un PC de l'installateur sert de serveur. L'API et les écrans du CRM et de l'espace client tournent sur le port 8502 (FastAPI, servi par uvicorn), le site sur le port 8600 (Tornado). Les téléphones du même Wi-Fi s'y connectent avec l'adresse IP locale du PC, trouvée automatiquement. Le navigateur charge les écrans une fois, puis n'échange que de petites requêtes HTTP en JSON avec l'API."),
  P("Le PC ne sort sur internet que pour deux choses : l'IA de Google, en HTTPS, et les liens WhatsApp, qui s'ouvrent sur le téléphone de l'équipe. Le site refuse les messages de plus de 64 Ko et limite les demandes par jour et par visiteur. L'API refuse les envois de plus de 64 Mo. Les deux serveurs passent en HTTPS dès qu'un certificat est fourni ; sur un vrai serveur, c'est Nginx qui s'en charge (chapitre 5)."),
  ...figure(UML("3_deploiement_actuel.png"), 15, "Diagramme de déploiement actuel"),
  H2("La base de données"),
  P("Une seule base SQLite contient toutes les données. Chaque ligne porte le numéro de son entreprise (company_id) : la base est prête à accueillir plusieurs installateurs. Chaque action est notée dans l'historique : qui, quoi, quand. La base est en mode WAL : une lecture ne bloque pas une écriture."),
  ...figure(UML("4_classes.png"), 15, "Diagramme de classes simplifié"),
  H2("Pourquoi ces outils"),
  ...table(["Outil", "Pourquoi ce choix", "Sa limite", "La suite prévue"], [
    ["React 18 et Vite", "Des écrans rapides sur téléphone, construits une fois en fichiers statiques", "Un second langage (JavaScript) à maintenir", "Garder"],
    ["FastAPI (Python)", "Une API claire, des entrées validées par des modèles, le même Python que les calculs", "Sessions gardées en mémoire : un redémarrage déconnecte", "Sessions dans la base avant plusieurs serveurs"],
    ["Tornado", "Un site léger, servi à part du CRM", "—", "Garder"],
    ["SQLite", "Un seul fichier, sans serveur, facile à sauvegarder", "Une seule écriture à la fois", "PostgreSQL quand il y aura beaucoup d'installateurs"],
    ["Gemini 3.5 Flash-Lite", "Lit bien les factures, pour moins de 0,01 DT", "Offre gratuite limitée, qui peut servir à entraîner l'IA", "Offre payante avant les vrais clients"],
  ], [3.4, 4.6, 4.4, 4.2], "Les choix techniques, leurs limites et la suite"),
];

const ch4 = [
  H1("4. L'intelligence artificielle", { label: "4" }),
  KEY("L'IA lit la facture et le toit ; l'installateur décide toujours."),
  H2("Lire une facture STEG"),
  P("Le commercial prend la facture du client en photo. La photo est réduite, puis envoyée à l'IA de Google avec des consignes précises et un schéma JSON : l'IA doit répondre par des champs, pas par du texte libre. SolarPilot vérifie ensuite chaque champ. Une valeur douteuse est marquée « à vérifier », jamais changée en silence. Le commercial corrige si besoin, choisit la taille de l'installation, et le devis PDF est prêt. Il peut être publié dans l'espace client."),
  P("L'écran ne parle qu'à l'API, en JSON. L'API vérifie la session et la photo, appelle le lecteur de facture, puis la logique (core/offer) calcule les tailles du devis."),
  ...figure(UML("5_sequence_facture.png"), 15, "Diagramme de séquence de la lecture d'une facture"),
  ...table(["Champ lu par l'IA", "Exemple (fictif)", "Contrôle de SolarPilot"], [
    ["Facture STEG ?", "oui", "Sinon, la photo est refusée"],
    ["Référence STEG", "12 345 678", "Obligatoire"],
    ["Période", "du 01/06 au 31/07/2026", "Fin après le début ; de 1 à 24 mois"],
    ["Consommation", "640 kWh", "Obligatoire ; plus de 0 et pas trop élevée par mois"],
    ["Montant à payer", "256,450 DT", "Entre la moitié et le double du tarif STEG pour ces kWh"],
    ["Relevé estimé", "non", "Si oui, le commercial est prévenu"],
  ], [4.0, 4.4, 8.2], "Exemple de champs lus et de contrôles"),
  H2("Lire le toit sur une photo 360°"),
  P("La taille de l'installation dépend aussi du toit : une citerne, une cage d'escalier ou le mur d'un voisin réduisent la place. À l'étape « Toit » du devis, le commercial ajoute une photo 360° du toit (deux fois plus large que haute, 25 Mo au plus). L'IA la lit avec un schéma JSON. Elle renvoie le type de toit, la surface libre, le nombre de panneaux, une implantation en rangées, les obstacles, l'ombre et un niveau de confiance."),
  P("SolarPilot vérifie la réponse. Il ne garde jamais plus de panneaux que la surface n'en permet : 4,5 m² par panneau sur une terrasse, avec l'espace entre les rangées, et 2,8 m² sur un toit incliné. Une implantation qui ne correspond pas au nombre de panneaux est retirée. Le commercial corrige ce nombre, puis il limite les tailles proposées par le devis. Si le toit est trop petit, l'écran le dit, par exemple : « Le toit limite le système à 4 panneaux : environ 75 % de la consommation couverte, au lieu de 6 panneaux sans limite »."),
  P("Cette lecture reste une estimation : une seule photo n'a pas d'échelle, et elle ne montre pas où est le sud. Sa précision n'est pas encore mesurée, faute de vraies photos 360° de toits. C'est la prochaine mesure à faire, avec le même banc d'essai que pour la facture."),
  H2("Choisir l'IA en mesurant"),
  P("Avant de choisir un modèle, nous l'avons mesuré sur des factures dont nous connaissons les vraies valeurs, et sur des cas difficiles : factures anormales et document qui n'est pas une facture STEG. Notre règle : prendre le modèle le moins cher qui atteint nos seuils."),
  ...table(["Mesure (Gemini 3.5 Flash-Lite)", "Résultat"], [
    ["Champs lus justement", "97 %"],
    ["Consommations (kWh) justes", "3 sur 3"],
    ["Cas difficiles bien traités", "85 %"],
    ["Réponses au format JSON valide", "6 sur 6"],
    ["Temps de lecture (médiane)", "11,7 s"],
    ["Coût par facture", "0,0009 $, soit moins de 0,01 DT"],
  ], [10.6, 6.0], "Résultats du banc d'essai (24/11/2026)"),
  P("Le test reste petit : 3 factures, lues 2 fois chacune. Un second modèle n'a pas pu être comparé, à cause de la limite de l'offre gratuite. Le banc d'essai est prêt : il suffit de le relancer pour chaque nouveau modèle."),
  H2("Les garde-fous"),
  ...BUL(["**L'IA ne décide jamais seule.** Elle lit la facture, estime le toit et donne un avis sur les papiers reçus ; c'est l'installateur qui valide.",
    "**L'assistant de l'espace client n'utilise pas l'IA.** Il répond avec des règles et une FAQ, donc il n'invente rien.",
    "**Une même photo n'est jamais payée deux fois.** La réponse est gardée, rangée par l'empreinte de la photo.",
    "**Des limites par jour** (par exemple 100 analyses de toit) protègent contre les abus et contre une facture d'IA trop élevée.",
    "**Pour l'instant, seulement des documents fictifs ou masqués**, car l'offre gratuite peut servir à entraîner l'IA. L'offre payante est prévue avant les vrais clients."]),
];

const loadRows = [
  ["10", "128", "0,01 s / 0,04 s", "0,15 s / 0,18 s", "0"],
  ["25", "313", "0,01 s / 0,02 s", "0,65 s / 0,73 s", "0"],
  ["50", "562", "0,01 s / 0,65 s", "0,65 s / 0,71 s", "0"],
  ["100", "873", "**0,02 s / 0,74 s**", "0,68 s / 0,86 s", "1"],
];
const ch5 = [
  H1("5. Sécurité, montée en charge et tests", { label: "5" }),
  KEY("Protéger les données des familles et tenir la charge : ce qui est en place, ce qui est mesuré, ce qui reste à faire."),
  H2("La sécurité"),
  P("La sécurité est pensée par couches. Le tableau montre ce qui est en place dans le code, et ce qui reste à faire. Un audit de sécurité avait trouvé 11 points : ceux qui comptaient pour la démonstration sont corrigés, les autres sont dans la dernière colonne."),
  ...table(["Couche", "En place (vérifié dans le code)", "Reste à faire"], [
    ["Comptes", "Un compte par personne. Mots de passe protégés (PBKDF2-SHA256, 200 000 tours, sel unique). Session dans un cookie HttpOnly et SameSite=Lax, Secure en HTTPS, fermée après 12 heures. Compte bloqué jusqu'au lendemain après 20 mauvais mots de passe", "—"],
    ["Espace client", "Lien secret de 128 bits, impossible à deviner. Code d'accès, bloqué après 5 erreurs par jour", "—"],
    ["Abus et coûts", "Limites par jour : questions, fichiers, contacts du site, demandes par visiteur (5 par jour)", "—"],
    ["Données", "Documents supprimés 90 jours après la fin d'un dossier. Photos réduites avant l'IA. Historique de qui a fait quoi. Sauvegarde quotidienne prévue : script testé, 14 copies gardées", "Chiffrer le disque du serveur"],
    ["API", "Écritures acceptées seulement en JSON, ou avec l'en-tête X-SolarPilot : un formulaire venu d'un autre site est refusé (CSRF). Envois limités à 64 Mo, photos 360° à 25 Mo. Documentation de l'API fermée par défaut", "—"],
    ["Réseau", "HTTPS (TLS 1.2 et 1.3) avec Nginx, HSTS. Messages du site limités à 64 Ko. Détails des erreurs cachés", "Un vrai certificat, sur un nom de domaine"],
    ["Logiciels", "FastAPI 0.166.0, React 18.3.1 et Pillow 13.0.0, versions fixées : failles connues corrigées", "Mises à jour régulières"],
    ["IA", "L'IA ne valide jamais une pièce seule", "Offre payante (données non utilisées pour l'entraînement)"],
  ], [2.6, 9.6, 4.4], "La sécurité par couches"),
  P("Pour la v2, une sonde automatique a envoyé 76 attaques simples à l'API : routes appelées sans session, dossier d'un autre client, faux types de fichiers, envois trop gros, formulaires venus d'un autre site. Aucune n'est passée."),
  H2("La montée en charge"),
  P("Nous avons testé la montée en charge pour de vrai, le 09/12/2026, sur la v2 : un PC de 8 processeurs, un seul processus de l'API, sans Nginx. Chaque utilisateur virtuel se connecte avec un vrai mot de passe, puis recharge l'écran d'accueil toutes les 2 à 4 secondes, bien plus souvent qu'un vrai utilisateur."),
  ...figure(FIG("charge.png"), 15, "Temps des 5 % de réponses les plus lentes (p95) : à 100 utilisateurs, l'écran reste sous la seconde"),
  ...table(["Utilisateurs actifs", "Écrans servis", "Écran : médiane / p95", "Connexion : médiane / p95", "Erreurs"], loadRows, [3.2, 2.6, 4.2, 4.4, 2.2], "Résultats du test de charge de la v2 (p95 : les 5 % de réponses les plus lentes)"),
  P("Jusqu'à 100 utilisateurs très actifs, l'écran s'affiche en moins d'une seconde avec un seul processus. Avec Streamlit, une seule copie dépassait 1,8 s dès 25 utilisateurs et saturait à 100 (test du 05/12/2026, dans Docker, sur 4 processeurs). Les deux montages ne sont pas identiques : la comparaison donne un ordre de grandeur, pas un rapport exact. La seule erreur à 100 utilisateurs est une connexion coupée. La connexion reste volontairement lente, car la protection des mots de passe coûte du calcul. Ces chiffres ne sont pas la capacité d'un vrai serveur."),
  ...table(["Aujourd'hui", "La limite", "La solution"], [
    ["Un seul PC", "S'il s'éteint, tout s'arrête", "Un serveur en ligne (VPS), surveillé"],
    ["SQLite", "Une seule écriture à la fois", "PostgreSQL ; le code passe déjà par une seule couche de données"],
    ["Fichiers sur le disque", "Une seule copie", "Sauvegarde quotidienne (script prêt), puis un stockage en ligne"],
    ["Sessions en mémoire", "Un redémarrage déconnecte ; une copie ne voit pas les sessions d'une autre", "Cookie sp_node de Nginx (même copie) aujourd'hui, sessions dans la base ensuite"],
    ["IA gratuite", "Appels limités", "Offre payante ; cache et limites déjà en place"],
  ], [4.0, 4.8, 7.8], "Les limites d'aujourd'hui et leurs solutions"),
  P("Le code est déjà prêt pour plusieurs entreprises, puisque chaque ligne de la base porte le numéro de son entreprise. Le diagramme ci-dessous montre le déploiement visé."),
  ...figure(UML("6_deploiement_cible.png"), 12.5, "Diagramme de déploiement cible"),
  H2("Les tests"),
  P("Le projet compte **191 tests automatiques** (pytest). Ils vérifient les calculs (tarifs STEG, taille de l'installation, PROSOL), la lecture de la facture et du toit, la base de données, les comptes et les limites, la sauvegarde, le site web et les routes de l'API : droits, quotas, fichiers refusés, limite du toit dans le devis. S'y ajoutent des essais dans le navigateur, la sonde de sécurité, le banc d'essai de l'IA (chapitre 4) et le test de charge ci-dessus."),
];

const conclusion = [
  H1("Conclusion"),
  P("**Ce qui est fait.** SolarPilot est un produit complet en trois parties : un site, un CRM et un espace client, reliés par une seule base. L'IA qui lit les factures est mesurée, pas supposée ; elle estime aussi la place sur le toit, sous le contrôle de l'installateur. La sécurité et la montée en charge sont testées : HTTPS, sauvegardes vérifiées, 76 attaques simples refusées, et 100 utilisateurs très actifs sous une seconde avec un seul processus."),
  P("**Ce que nous avons appris.** Changer de cap quand le marché parle : le suivi des dossiers compte plus que le devis. Mesurer au lieu de supposer, pour l'IA comme pour la charge. Et changer d'outil quand il limite le produit : le passage de Streamlit à React et FastAPI a rendu les écrans plus rapides et mieux adaptés au téléphone."),
  P("**Nos limites, dites franchement.** Aucun entretien réel avec des installateurs pour l'instant. Une cible principale sans doute petite. Deux concurrents tunisiens déjà présents. Un test de charge fait sur un seul PC. Une lecture du toit dont la précision n'est pas encore mesurée. Et une première année négative dans le calcul prudent (−1 326 DT)."),
  P("**La suite.** Trois essais gratuits avec des installateurs de la liste de l'ANME. L'option batterie, maintenant que la STEG l'autorise. Un serveur en ligne, avec un vrai certificat. La mesure de la lecture du toit sur de vraies photos 360°. Et la mesure des délais de paiement, avant et après SolarPilot, pour prouver ce que l'outil apporte."),
  KEY("Le problème de l'installateur n'est pas le toit, c'est le suivi."),
];

const glossary = [
  ["ANME", "Agence nationale pour la maîtrise de l'énergie : elle gère PROSOL et agrée les installateurs"],
  ["STEG", "Société tunisienne de l'électricité et du gaz : elle étudie le dossier et met l'installation en service"],
  ["PROSOL Elec", "Programme qui aide les familles à poser des panneaux solaires (subvention et crédit)"],
  ["FTE", "Fonds de transition énergétique, qui paie la subvention"],
  ["CRM", "Logiciel de gestion de la relation client : contacts, devis, suivi des dossiers"],
  ["kWc, MW", "Puissance d'une installation solaire (1 MW = 1 000 kWc)"],
  ["Photo 360°", "Photo panoramique deux fois plus large que haute, qui montre tout le toit autour du photographe"],
];

const annexes = [
  H1("Annexe A. Glossaire", { label: "A" }),
  ...table(["Terme", "Signification"], glossary, [3.6, 13.0], "Glossaire"),
  H1("Annexe B. La trésorerie mois par mois", { label: "B" }),
  P("Mêmes règles que le business plan : 600 DT de coûts fixes par mois, 1 000 DT pour créer l'entreprise en décembre, 2 DT de coût par client et par mois, 5 % de clients qui partent chaque mois, prix moyen de 62,1 DT. Les clients actifs ont des décimales, car la perte de 5 % est une moyenne."),
  ...table(["Mois", "Nouveaux clients", "Clients actifs", "Revenus (DT)", "Coûts (DT)", "Résultat (DT)", "Trésorerie (DT)"], cashRows, [2.8, 2.0, 2.0, 2.5, 2.3, 2.5, 2.5], "Trésorerie de la première année"),
  H1("Annexe C. Les règles PROSOL utilisées par le devis", { label: "C" }),
  P("Ces règles sont dans le fichier data/prosol.json du projet. « Vérifié » veut dire tiré d'un texte officiel (STEG, ANME) ; « à confirmer » veut dire tiré de la presse ou d'un ancien document."),
  ...table(["Règle", "Statut", "Source"], rules, [9.0, 2.2, 5.4], "Les règles PROSOL et leurs sources", { firstBold: false, keep: false }),
];

// built last, once every [[key]] above has its number; placed after the conclusion, as in the reference
const unused = Object.keys(SOURCES).filter((k) => !citeOrder.includes(k));
if (unused.length) throw new Error(`sources never cited: ${unused}`);
const references = [
  H1("Références", { newPage: false }),
  ...citeOrder.map((k, i) => new Paragraph({ tabStops: [{ type: TabStopType.LEFT, position: 567 }], indent: { left: 567, hanging: 567 }, spacing: { after: 60 },
    children: [new TextRun({ text: `[${i + 1}]`, bold: true, size: 22 }), new TextRun({ text: "\t", size: 22 }),
      new ExternalHyperlink({ link: SOURCES[k][1], children: [new TextRun({ text: typo(SOURCES[k][0]), size: 22 })] })] })),
];

const footer = new Footer({ children: [new Paragraph({ alignment: AlignmentType.CENTER, children: [new TextRun({ children: [PageNumber.CURRENT] })] })] });

const doc = new Document({
  creator: "SolarPilot", title: "SolarPilot : rapport de projet", description: "Rapport de projet ENISo, décembre 2026",
  styles: {
    default: {
      document: { run: { font: "Times New Roman", size: 24, language: { value: "fr-FR" } }, paragraph: { spacing: { before: 0, after: 0, line: 240 } } },
      heading1: { run: { font: "Times New Roman", size: 48, bold: true, color: "000000" }, paragraph: { spacing: { before: 0, after: 300 }, keepNext: true } },
      heading2: { run: { font: "Times New Roman", size: 26, bold: true, color: "000000" }, paragraph: { spacing: { before: 240, after: 100 }, keepNext: true } },
    },
    paragraphStyles: [       // Word fills the table of contents with this style
      { id: "TOC1", name: "toc 1", basedOn: "Normal", next: "Normal", run: { bold: true }, paragraph: { spacing: { before: 200, after: 40 } } },
    ],
  },
  numbering: { config: [{ reference: "dash", levels: [{ level: 0, format: LevelFormat.BULLET, text: "—", alignment: AlignmentType.LEFT,
    style: { paragraph: { indent: { left: 640, hanging: 340 } } } }] }] },
  sections: [{
    properties: { titlePage: true, page: { size: { width: 11906, height: 16838 }, margin: { top: 1700, bottom: 1700, left: 1701, right: 1701, header: 708, footer: 708 } } },
    footers: { default: footer, first: new Footer({ children: [new Paragraph({ children: [] })] }) },
    children: [...cover, ...front, ...intro, ...ch1, ...ch2, ...ch3, ...ch4, ...ch5, ...conclusion, ...references, ...annexes],
  }],
});

Packer.toBuffer(doc).then((buf) => {
  fs.writeFileSync(OUT, buf);
  console.log(`ok: ${OUT} (${citeOrder.length} sources, ${rules.length} règles PROSOL)`);
});
