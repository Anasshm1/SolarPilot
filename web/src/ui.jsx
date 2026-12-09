// Small pieces shared by the screens: chips, steps, numbers, tables, calendar, menus, the 360° viewer.
import { useEffect, useRef, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api, useLoad } from "./api.js";

// kind -> [background, text]: green done, blue in progress, red refused, gray not started
const CHIPS = {
  ok: ["#DCFCE7", "#166534"], info: ["#DBEAFE", "#1E40AF"], bad: ["#FEE2E2", "#991B1B"],
  neutral: ["#F3EEE8", "#5B4D42"], hot: ["#F97316", "#2B2118"], warm: ["#FFEDD5", "#9A3412"],
  cold: ["#E2E8F0", "#334155"], action: ["#FFEDD5", "#9A3412"],
};

export function Chip({ chip }) {
  if (!chip) return null;
  const [background, color] = CHIPS[chip.kind] || CHIPS.neutral;
  return <span className="sp-chip" style={{ background, color }}>{chip.text}</span>;
}

const Check = () => (
  <svg width="11" height="11" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="3.5"
    strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><polyline points="20 6 9 17 4 12" /></svg>
);

export const Logo = () => (
  <svg width="44" height="44" viewBox="0 0 44 44" aria-hidden="true">
    <rect width="44" height="44" rx="12" fill="#F97316" /><circle cx="22" cy="22" r="7" fill="#2B2118" />
    <g stroke="#2B2118" strokeWidth="2.6" strokeLinecap="round">
      <line x1="22" y1="7" x2="22" y2="10.5" /><line x1="22" y1="33.5" x2="22" y2="37" />
      <line x1="7" y1="22" x2="10.5" y2="22" /><line x1="33.5" y1="22" x2="37" y2="22" />
      <line x1="11.4" y1="11.4" x2="13.9" y2="13.9" /><line x1="30.1" y1="30.1" x2="32.6" y2="32.6" />
      <line x1="11.4" y1="32.6" x2="13.9" y2="30.1" /><line x1="30.1" y1="13.9" x2="32.6" y2="11.4" />
    </g>
  </svg>
);

// The 7 steps as dots: done (check), current (ring), next (gray ring). Labels show on hover.
export function Steps({ position, total, labels }) {
  const parts = [];
  for (let i = 1; i <= total; i++) {
    const title = labels ? `${i}. ${labels[i - 1]}` : undefined;
    if (i > 1) parts.push(<span key={`l${i}`} className={`sp-link${i <= position ? " done" : ""}`} />);
    parts.push(i < position
      ? <span key={i} className="sp-dot done" title={title}><Check /></span>
      : <span key={i} className={`sp-dot ${i === position ? "now" : "next"}`} title={title} />);
  }
  return <div className="sp-steps" role="img" aria-label={`Étape ${position} sur ${total}`}>{parts}</div>;
}

export function Flow({ labels, current }) {
  return (
    <div className="sp-flow" aria-label={`Étape ${current + 1} sur ${labels.length}`}>
      {labels.map((label, i) => (
        <span key={label} style={{ display: "contents" }}>
          {i > 0 && <span className="sp-flow-sep" />}
          <span className={`sp-flow-step ${i < current ? "done" : i === current ? "now" : "next"}`}>
            <span className="sp-flow-n">{i < current ? <Check /> : i + 1}</span>{label}
          </span>
        </span>
      ))}
    </div>
  );
}

const DELTA_COLORS = { up: "#166534", down: "#991B1B", flat: "var(--muted)" };

export function Kpis({ tiles }) {
  return (
    <div className="sp-kpis">
      {tiles.map((t) => (
        <div className="sp-kpi" key={t.label}>
          <div className="sp-kpi-label">{t.label}</div>
          <div className="sp-kpi-value">{t.value}</div>
          <div className="sp-kpi-delta" style={{ color: DELTA_COLORS[t.kind] || DELTA_COLORS.flat }}>{t.delta}</div>
        </div>
      ))}
    </div>
  );
}

// One series as horizontal bars: label, bar, value (the value is always written).
export function Bars({ rows, unit = "" }) {
  const top = Math.max(1, ...rows.map((r) => r[1]));
  return (
    <div className="sp-bars">
      {rows.map(([label, n]) => (
        <div className="sp-bar-row" key={label} title={`${label} : ${n} ${unit}`.trim()}>
          <span>{label}</span>
          <span><div className="sp-bar" style={{ width: n ? `${((100 * n) / top).toFixed(1)}%` : 0 }} /></span>
          <span className="sp-num">{n}</span>
        </div>
      ))}
    </div>
  );
}

export function Table({ headers, rows, numericFrom = 1 }) {
  const cls = (i) => (i >= numericFrom ? "sp-num" : undefined);
  return (
    <div className="sp-table-wrap">
      <table className="sp-table">
        <thead><tr>{headers.map((h, i) => <th key={h} className={cls(i)}>{h}</th>)}</tr></thead>
        <tbody>{rows.map((r, k) => <tr key={k}>{r.map((v, i) => <td key={i} className={cls(i)}>{v}</td>)}</tr>)}</tbody>
      </table>
    </div>
  );
}

const WEEKDAYS = ["Lun", "Mar", "Mer", "Jeu", "Ven", "Sam", "Dim"];

// Two weeks of reminders, Monday first: the day, how many reminders, and (on a PC) the names.
export function Calendar({ days }) {
  const total = days.reduce((n, d) => n + d.names.length, 0);
  return (
    <div className="sp-cal" role="img" aria-label={`Agenda : ${total} rappel(s) sur deux semaines`}>
      {WEEKDAYS.map((d) => <div className="sp-cal-h" key={d}>{d}</div>)}
      {days.map((d, i) => (
        <div className={`sp-cal-d ${d.kind}`} key={i}>
          <div className="sp-cal-top"><span>{d.day}</span>{d.names.length > 0 && <span className="sp-cal-n">{d.names.length}</span>}</div>
          {d.names.slice(0, 2).map((n) => <div className="sp-cal-item" key={n}>{n}</div>)}
          {d.names.length > 2 && <div className="sp-cal-item">+{d.names.length - 2}</div>}
        </div>
      ))}
    </div>
  );
}

export const Section = ({ children }) => <div className="sp-section">{children}</div>;
export const Field = ({ label, children }) => <label className="field"><span>{label}</span>{children}</label>;

export function Alert({ kind = "ok", children }) {
  if (!children) return null;
  return <div className={`alert ${kind}`} role={kind === "bad" ? "alert" : "status"}>{children}</div>;
}

export function Tabs({ labels, render }) {
  const [open, setOpen] = useState(0);
  return (
    <>
      <div className="tabs" role="tablist">
        {labels.map((label, i) => (
          <button key={i} type="button" role="tab" aria-selected={open === i} className={`tab${open === i ? " on" : ""}`}
            onClick={() => setOpen(i)}>{label}</button>
        ))}
      </div>
      <div role="tabpanel">{render(open)}</div>
    </>
  );
}

// A button that opens a small panel (a popover). Closes on a click outside or Escape.
export function Menu({ label, full, quiet, children }) {
  const [open, setOpen] = useState(false);
  const box = useRef(null);
  useEffect(() => {
    if (!open) return undefined;
    const outside = (e) => { if (!box.current?.contains(e.target)) setOpen(false); };
    const escape = (e) => { if (e.key === "Escape") setOpen(false); };
    document.addEventListener("mousedown", outside);
    document.addEventListener("keydown", escape);
    return () => { document.removeEventListener("mousedown", outside); document.removeEventListener("keydown", escape); };
  }, [open]);
  return (
    <div className={`menu${quiet ? " right" : ""}`} ref={box}>
      <button type="button" className={`btn${full ? " full" : ""}${quiet ? " quiet" : ""}`} aria-expanded={open}
        onClick={() => setOpen(!open)}>{label}</button>
      {open && <div className="menu-panel">{children(() => setOpen(false))}</div>}
    </div>
  );
}

const NEXT_REMINDERS = [["Demain", 1], ["Dans 3 jours", 3], ["Dans 1 semaine", 7], ["Pas de rappel", 0]];

// A call, a follow-up or a reminder is done, and the next reminder is planned in the same tap.
export function DoneMenu({ customerId, kind, label, onDone, full }) {
  return (
    <Menu label={label} full={full}>
      {(close) => (
        <>
          <div className="caption">C'est fait. Prochain rappel ?</div>
          {NEXT_REMINDERS.map(([text, days]) => (
            <button key={days} type="button" className="btn full" onClick={async () => {
              await api.post(`/api/customers/${customerId}/done`, { kind, days });
              close();
              onDone();
            }}>{text}</button>
          ))}
        </>
      )}
    </Menu>
  );
}

// One customer on a card: name, step, heat, one line of detail, "Ouvrir" on the right.
export function CustomerRow({ row }) {
  return (
    <div className="card card-row">
      <div className="grow">
        <div className="sp-row-title">{row.name} <Chip chip={row.stage} /> <Chip chip={row.temperature} /></div>
        <div className="sp-muted">{row.detail}</div>
      </div>
      <Link className="btn" to={`/clients/${row.id}`}>Ouvrir</Link>
    </div>
  );
}

// The short form of a new client (no bill needed), shown after "Nouveau client".
export function NewContactForm() {
  const navigate = useNavigate();
  const [opts] = useLoad("/api/options");
  const [error, setError] = useState("");
  if (!opts) return null;
  async function submit(e) {
    e.preventDefault();
    const f = new FormData(e.currentTarget);
    try {
      const { id } = await api.post("/api/customers", {
        name: f.get("name"), phone: f.get("phone"), source: f.get("source"),
        salesperson: f.get("salesperson"), note: f.get("note"),
      });
      navigate(`/clients/${id}`);
    } catch (err) { setError(err.message); }
  }
  return (
    <form className="form" onSubmit={submit}>
      <Field label="Nom"><input name="name" maxLength={80} /></Field>
      <Field label="Téléphone"><input name="phone" maxLength={20} inputMode="tel" placeholder="22 123 456" /></Field>
      <div className="pair">
        <Field label="Source"><select name="source">{opts.sources.map((s) => <option key={s}>{s}</option>)}</select></Field>
        <Field label="Commercial">
          <select name="salesperson" defaultValue={opts.team.includes(opts.me) ? opts.me : ""}>
            <option value="">Non attribué</option>
            {opts.team.map((n) => <option key={n}>{n}</option>)}
          </select>
        </Field>
      </div>
      <Field label="Note"><input name="note" maxLength={500} placeholder="Ex. : maison à Hammam Sousse, veut installer cet été" /></Field>
      <button className="btn primary full">Enregistrer</button>
      <Alert kind="bad">{error}</Alert>
    </form>
  );
}

export const Loading = () => <p className="caption" role="status">Chargement…</p>;

const PANNELLUM = "https://cdnjs.cloudflare.com/ajax/libs/pannellum/2.5.6/pannellum";
let pannellum = null;

function loadPannellum() {
  pannellum ||= new Promise((resolve, reject) => {
    const css = Object.assign(document.createElement("link"), { rel: "stylesheet", href: `${PANNELLUM}.css` });
    const js = Object.assign(document.createElement("script"), { src: `${PANNELLUM}.js` });
    js.onload = () => resolve(window.pannellum);
    js.onerror = reject;
    document.head.append(css, js);
  });
  return pannellum;
}

// A 360° photo you turn with a finger or the mouse. Without internet: the flat photo.
export function Pano({ src, height = 300 }) {
  const box = useRef(null);
  const [flat, setFlat] = useState(false);
  useEffect(() => {
    let live = true;
    let viewer;
    loadPannellum()
      .then((p) => {
        if (live && box.current) {
          viewer = p.viewer(box.current, { type: "equirectangular", panorama: src, autoLoad: true, compass: false,
            showZoomCtrl: false });
        }
      })
      .catch(() => { pannellum = null; if (live) setFlat(true); });
    return () => { live = false; viewer?.destroy(); };
  }, [src]);
  if (flat) return <img src={src} alt="Toit en 360°" style={{ width: "100%", borderRadius: 12 }} />;
  return <div ref={box} className="pano" style={{ height }} role="img" aria-label="Toit en 360° : tournez avec le doigt ou la souris" />;
}

// Empties the file fields of a form once it was sent (the other fields keep the saved values).
export const clearFiles = (form) => form.querySelectorAll("input[type=file]").forEach((input) => { input.value = ""; });
