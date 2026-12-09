// Devis from a STEG bill, in 4 steps: Facture -> Toit -> Devis -> Envoi. The 360° roof photo is recommended, not required;
// the AI reads it, the installer checks the number of panels it allows, and no size goes above it. For a new customer, or an existing contact
// (/devis?client=<id>). Every number comes from the API: this screen only shows and sends.
import { useEffect, useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { api, useLoad, useTitle } from "../api.js";
import { Alert, Field, Flow, Kpis, Loading, Pano } from "../ui.jsx";

export default function NewOffer() {
  const client = new URLSearchParams(useLocation().search).get("client");
  const navigate = useNavigate();
  const [start, , startError] = useLoad(`/api/offer/start${client ? `?customer=${encodeURIComponent(client)}` : ""}`);
  const [view, setView] = useState(null);        // the bill, its form, the sizes to choose from
  const [editing, setEditing] = useState(false);
  const [choice, setChoice] = useState(0);
  const [saved, setSaved] = useState(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [photoKey, setPhotoKey] = useState(0);   // a fresh file field: the same photo can be chosen again
  const [roof, setRoof] = useState(null);        // {file, panels, reading}: the roof step passed, with or without a photo
  const panels = roof?.panels || null;           // the roof's limit, sent with every calculation
  const who = start?.customer;
  useTitle(who ? `Devis · ${who.name}` : "Devis");

  function reset() {
    setView(null); setEditing(false); setSaved(null); setError(""); setPhotoKey((k) => k + 1); setRoof(null);
  }
  useEffect(reset, [client]);

  // A reading or a correction of the bill: the new sizes, the recommended one chosen.
  async function show(request) {
    setBusy(true);
    setError("");
    try {
      const v = await request;
      setView(v);
      setChoice(Math.max(v.options.length - 1, 0));
      return v;
    } catch (e) {
      setError(e.message);
      return null;
    } finally {
      setBusy(false);
    }
  }

  if (startError && !start) return <Alert kind="bad">{startError}</Alert>;
  if (!start) return <Loading />;
  const typing = view && (editing || !view.line);
  const step = !view || typing ? 0 : !roof ? 1 : saved ? 3 : 2;

  return (
    <>
      <button type="button" className="btn" onClick={() => navigate(who ? `/clients/${who.id}` : "/")}>← Retour</button>
      <h1>{who ? `Devis · ${who.name}` : "Devis"}</h1>
      <Flow labels={["Facture", "Toit", "Devis", "Envoi"]} current={step} />

      {!view && (
        <>
          {start.sent_bill && (
            <div className="card">
              <p><b>Facture envoyée par le client</b></p>
              <img className="bill-photo" src={`/api/customers/${who.id}/documents/${start.sent_bill}/file`} alt="Facture envoyée par le client" />
              <div className="stack">
                <button type="button" className="btn primary" disabled={busy}
                  onClick={() => show(api.post("/api/offer/read-sent", { customer_id: who.id }))}>Lire cette facture</button>
              </div>
            </div>
          )}
          <div className="form">
            <Field label="Photo de la facture STEG">
              <input key={photoKey} type="file" accept="image/jpeg,image/png,image/webp" disabled={busy} onChange={async (e) => {
                const file = e.target.files[0];
                if (!file) return;
                const form = new FormData();
                form.append("photo", file);
                if (!(await show(api.upload("/api/offer/read", form)))) setPhotoKey((k) => k + 1);
              }} />
            </Field>
            {busy && <p className="caption" role="status">Lecture de la facture…</p>}
            <Alert kind="bad">{error}</Alert>
          </div>
          <button type="button" className="btn" onClick={() => { setView(start.empty); setEditing(true); }}>Taper les chiffres</button>
        </>
      )}

      {typing && (
        <>
          <form className="form" onSubmit={async (e) => {
            e.preventDefault();
            const f = new FormData(e.currentTarget);
            const edit = { kwh: Number(f.get("kwh")), months: Number(f.get("months")), kva: Number(f.get("kva") || 0), end: f.get("end") };
            if (await show(api.post("/api/offer/preview", { bill: view.bill, edit, roof_panels: panels }))) setEditing(false);
          }}>
            <p><b>Valeurs de la facture</b></p>
            <Field label="Consommation (kWh)"><input name="kwh" type="number" min="0" step="1" defaultValue={view.form.kwh} /></Field>
            <div className="pair">
              <Field label="Nombre de mois"><input name="months" type="number" min="1" max="12" step="1" required defaultValue={view.form.months} /></Field>
              <Field label="Puissance (kVA)"><input name="kva" type="number" min="0" max="30" step="1" defaultValue={view.form.kva} /></Field>
            </div>
            <Field label="Date de fin de la facture"><input name="end" type="date" required defaultValue={view.form.end} /></Field>
            <button className="btn primary full" disabled={busy}>OK</button>
            <Alert kind="bad">{error}</Alert>
          </form>
          <button type="button" className="btn" onClick={reset}>Annuler</button>
        </>
      )}

      {view && !typing && !roof && <Roof who={who} sent={start.roof} before={panels} onDone={async (r) => {
        // a new roof limit: the sizes are calculated again from the same bill values
        if ((r.panels || null) !== panels && !(await show(api.post("/api/offer/preview",
          { bill: view.bill, edit: view.form, roof_panels: r.panels || null })))) return;
        setRoof(r);
      }} />}
      {view && !typing && !roof && <Alert kind="bad">{error}</Alert>}

      {view && !typing && roof && (
        <>
          {view.check && !saved && <Alert kind="warn">Vérifiez la consommation sur la facture.</Alert>}
          {view.estimated && <Alert kind="info">Facture estimée : la STEG n'a pas lu le compteur cette fois. La vraie consommation
            peut être un peu différente. Si possible, utilisez une facture avec un vrai relevé.</Alert>}
          <div className="card card-row">
            <div className="grow"><b>Facture :</b> {view.line}</div>
            <button type="button" className="btn" disabled={!!saved} onClick={() => setEditing(true)}>Modifier</button>
          </div>
          <div className="card card-row">
            <div className="grow"><b>Toit :</b> {roof.file ? "photo 360° ajoutée" : start.roof ? "photo 360° déjà dans le dossier" : "pas de photo 360°"}
              {panels ? ` · ${panels} panneaux au plus` : ""}
              {roof.reading?.placement && <><br /><span className="caption">{roof.reading.placement}</span></>}</div>
            <button type="button" className="btn" disabled={!!saved} onClick={() => setRoof(null)}>Modifier</button>
          </div>
          {view.roof_note && <Alert kind="info">{view.roof_note}</Alert>}
          <Alert kind="bad">{view.error}</Alert>
          {view.options.length > 0 && (
            <Offer view={view} choice={choice} setChoice={setChoice} saved={saved}>
              {saved ? <Sent saved={saved} again={() => { reset(); navigate("/devis"); }} />
                : <SendForm view={view} who={who} choice={choice} roofFile={roof.file} panels={panels} onSaved={setSaved} cancel={reset} />}
            </Offer>
          )}
        </>
      )}
    </>
  );
}

function Offer({ view, choice, setChoice, saved, children }) {
  const o = view.options[choice];
  return (
    <>
      <div className="radios" role="radiogroup" aria-label="Taille">
        {view.options.map((x, i) => (
          <label key={x.name}><input type="radio" name="size" value={x.name} checked={choice === i} disabled={!!saved} onChange={() => setChoice(i)} />{x.name}</label>
        ))}
      </div>
      <div className="card">
        <Kpis tiles={o.kpis} />
        <p><b>{o.system}</b><br />{o.price}<b>{o.net}</b></p>
      </div>
      {o.note && <p className="caption">{o.note}</p>}
      {children}
    </>
  );
}

// The roof step: the 360° photo already in the file, or a new one. The AI reads it (free area, panels,
// obstacles, shade, layout); the installer keeps or corrects the number of panels. Recommended, never required.
const SHADE = { aucune: "aucune", partielle: "partielle", forte: "forte", inconnue: "non visible" };
function Roof({ who, sent, before, onDone }) {
  const [file, setFile] = useState(null);
  const [url, setUrl] = useState("");
  const [error, setError] = useState("");
  const [key, setKey] = useState(0);
  const [reading, setReading] = useState(null);
  const [count, setCount] = useState(before ? String(before) : "");
  const [busy, setBusy] = useState(false);
  useEffect(() => () => { if (url) URL.revokeObjectURL(url); }, [url]);
  const useSent = sent && !file;
  const src = useSent ? `/api/customers/${who.id}/documents/${sent}/pano` : url;

  async function choose(e) {
    const f = e.target.files[0];
    setError("");
    if (!f) return;
    const local = URL.createObjectURL(f);
    const ratio = await new Promise((done) => {
      const img = new Image();
      img.onload = () => done(img.width / img.height);
      img.onerror = () => done(0);
      img.src = local;
    });
    const problem = f.size > 25 * 1024 * 1024 ? "Photo trop lourde (25 Mo maximum)."
      : ratio < 1.9 || ratio > 2.1 ? "Ce n'est pas une photo 360° : elle doit être deux fois plus large que haute." : "";
    if (problem) { URL.revokeObjectURL(local); setError(problem); setKey((k) => k + 1); return; }
    setFile(f); setUrl(local); setReading(null);
  }

  async function analyse() {
    const form = new FormData();
    if (useSent) { form.append("customer_id", who.id); form.append("document_id", sent); } else form.append("photo", file);
    setBusy(true); setError("");
    try {
      const r = await api.upload("/api/offer/roof", form);
      setReading(r);
      if (r.max_panels) setCount(String(r.max_panels));
    } catch (e) { setError(e.message); } finally { setBusy(false); }
  }

  const n = Number(count);
  const valid = count === "" || (Number.isInteger(n) && n >= 1 && n <= 200);
  const done = (withPhoto) => onDone({ file: withPhoto ? file : null, panels: withPhoto && count ? n : null, reading: withPhoto ? reading : null });
  return (
    <>
      {useSent && <p><b>Photo 360° du toit déjà dans le dossier</b></p>}
      <div className="form">
        <Field label={useSent ? "Ou une nouvelle photo 360°" : "Photo 360° du toit (recommandée)"}>
          <input key={key} type="file" accept="image/jpeg,image/png,image/webp" onChange={choose} />
        </Field>
        {!src && <p className="caption">Debout au milieu du toit, avec un appareil 360° ou le mode « Photo Sphere » du téléphone.
          Elle est ajoutée au dossier du client avec le devis.</p>}
      </div>
      {src && <Pano src={src} />}
      {src && (
        <div className="card">
          <button type="button" className="btn" disabled={busy} onClick={analyse}>
            {busy ? "Analyse du toit…" : reading ? "Analyser à nouveau" : "Analyser le toit avec l'IA"}</button>
          {reading && (
            <>
              <p><b>{reading.max_panels ? `Place pour environ ${reading.max_panels} panneaux` : "Nombre de panneaux non estimé"}</b>
                {reading.usable_area_m2 ? ` · ${String(reading.usable_area_m2).replace(".", ",")} m² libres` : ""}
                {` · ${reading.roof_type === "incline" ? "toit incliné" : reading.roof_type === "terrasse" ? "terrasse" : "type de toit non reconnu"}`}
                {` · confiance ${reading.confidence}`}</p>
              {reading.rows && reading.panels_per_row && <Grid rows={reading.rows} perRow={reading.panels_per_row} />}
              <p>Obstacles : {reading.obstacles.length ? reading.obstacles.join(", ") : "aucun vu"}<br />
                Ombre : {SHADE[reading.shading]}{reading.shading_source ? ` (${reading.shading_source})` : ""}</p>
              {reading.placement && <p>Implantation : {reading.placement}</p>}
              <p className="caption">Estimation de l'IA sur une seule photo, sans mesure : vérifiez le nombre de panneaux.</p>
            </>
          )}
          <Field label="Panneaux maximum sur le toit (vide : pas de limite)">
            <input type="number" min="1" max="200" step="1" value={count} onChange={(e) => setCount(e.target.value)} />
          </Field>
          {!valid && <Alert kind="bad">Entrez un nombre entre 1 et 200, ou laissez vide.</Alert>}
        </div>
      )}
      <Alert kind="bad">{error}</Alert>
      <div className="stack">
        <button type="button" className="btn primary full" disabled={!src || !valid || busy} onClick={() => done(true)}>
          {useSent ? "Continuer avec cette photo" : "Continuer"}</button>
        {!useSent && <button type="button" className="btn" onClick={() => done(false)}>Continuer sans photo</button>}
      </div>
      {!src && <Alert kind="warn">Recommandée : l'IA estime la place sur le toit et le devis en tient compte. Elle évite souvent une visite.</Alert>}
    </>
  );
}

// The layout proposed by the AI, as a small plan: one square per panel.
function Grid({ rows, perRow }) {
  return (
    <div className="roof-grid" role="img" aria-label={`${rows} rangées de ${perRow} panneaux`}>
      {Array.from({ length: rows }, (_, r) => (
        <div key={r} className="roof-row">{Array.from({ length: perRow }, (_, i) => <span key={i} />)}</div>
      ))}
      <p className="caption">{rows} rangée{rows > 1 ? "s" : ""} de {perRow} panneau{perRow > 1 ? "x" : ""}</p>
    </div>
  );
}

function SendForm({ view, who, choice, roofFile, panels, onSaved, cancel }) {
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  return (
    <>
      <form className="form" onSubmit={async (e) => {
        e.preventDefault();
        const f = new FormData(e.currentTarget);
        setBusy(true);
        setError("");
        try {
          const saved = await api.post("/api/offers", { bill: view.bill, choice, name: f.get("name"), phone: f.get("phone"),
            customer_id: who ? who.id : null, roof_panels: panels });
          if (roofFile) {                    // the devis is saved first: a refused photo never loses it
            const photo = new FormData();
            photo.append("doc_type", "roof_360");
            photo.append("file", roofFile);
            try { await api.upload(`/api/customers/${saved.customer_id}/documents`, photo); saved.roof = "ok"; }
            catch (err) { saved.roof = err.message; }
          }
          onSaved(saved);
        } catch (err) { setError(err.message); } finally { setBusy(false); }
      }}>
        <div className="pair">
          <Field label="Nom du client"><input name="name" maxLength={80} defaultValue={who ? who.name : view.bill.customer_name || ""} /></Field>
          <Field label="Téléphone"><input name="phone" maxLength={20} inputMode="tel" placeholder="22 123 456" defaultValue={who ? who.phone : ""} /></Field>
        </div>
        <button className="btn primary full" disabled={busy}>Créer le devis</button>
        <Alert kind="bad">{error}</Alert>
      </form>
      <button type="button" className="btn" onClick={cancel}>Annuler</button>
    </>
  );
}

// Publish first: the WhatsApp message then carries the link of the customer space.
function Sent({ saved, again }) {
  const [published, setPublished] = useState(false);
  const [error, setError] = useState("");
  return (
    <>
      <Alert>Devis enregistré dans la fiche de {saved.name}.</Alert>
      {saved.roof === "ok" && <Alert>Photo 360° du toit ajoutée au dossier.</Alert>}
      {saved.roof && saved.roof !== "ok" && <Alert kind="bad">Photo 360° non ajoutée : {saved.roof} Le client peut l'envoyer depuis son espace.</Alert>}
      {saved.merged && <Alert kind="info">Ce client était déjà dans le CRM : le devis est ajouté à sa fiche, sans doublon.</Alert>}
      {published ? <Alert>Étude publiée dans l'espace client.</Alert> : (
        <>
          <button type="button" className="btn primary full" onClick={async () => {
            try { await api.post(`/api/customers/${saved.customer_id}/publish`); setPublished(true); } catch (e) { setError(e.message); }
          }}>Publier dans l'espace client</button>
          <p className="caption">Le client verra « Mon étude » dans son espace : installation, factures avant et après, économies,
            prix et subvention. Le message WhatsApp donne le lien une fois l'étude publiée.</p>
        </>
      )}
      <Alert kind="bad">{error}</Alert>
      <div className="pair">
        {saved.whatsapp ? <a className={`btn${published ? " primary" : ""}`} target="_blank" rel="noreferrer"
          href={saved.whatsapp[published ? "published" : "draft"]}>Envoyer sur WhatsApp</a> : <span />}
        <a className="btn" href={`/api/customers/${saved.customer_id}/offer.pdf`} download="devis_solaire.pdf">Télécharger le devis</a>
      </div>
      <div className="pair">
        <Link className="btn" to={`/clients/${saved.customer_id}`}>Voir le client</Link>
        <button type="button" className="btn" onClick={again}>Faire un autre devis</button>
      </div>
    </>
  );
}
