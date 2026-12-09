// Customer space: what the customer sees with their private link (/Client?t=<token>).
// Only this customer's own project, never notes or history. The link opens with a code (the last
// 4 digits of the phone), so a forwarded link alone shows nothing. Branded with the installer's name.
import { useState } from "react";
import { useLocation } from "react-router-dom";
import { api, useLoad, useTitle } from "../api.js";
import { Alert, Chip, Field, Kpis, Menu, Pano, Section, Steps } from "../ui.jsx";

const RECEIVED = { text: "Reçue", kind: "ok" };
const TO_SEND = { text: "À envoyer", kind: "neutral" };
const PHOTOS = "image/jpeg,image/png,image/webp";
const FILE_TYPES = `${PHOTOS},application/pdf`;

// Before the devis: the bill (photo + amount: an estimate at once) and, if the customer wants, the roof.
function StudyFiles({ f, base, submit, say }) {
  const billForm = (
    <form className="form" onSubmit={submit("bill", "bill_sent")}>
      <p className="caption">Votre dernière facture STEG : la photo, et le montant écrit à côté de « TOTAL ÉLECTRICITÉ ».</p>
      <Field label="Photo de la facture STEG"><input name="photo" type="file" accept={FILE_TYPES} /></Field>
      <div className="pair">
        <Field label="Total électricité (DT)"><input name="amount" type="number" min="0" max="100000" step="any" placeholder="Ex. : 92" /></Field>
        <Field label="Pour combien de mois ?"><select name="months">{f.months.map((m) => <option key={m}>{m}</option>)}</select></Field>
      </div>
      <button className="btn primary full">Envoyer ma facture</button>
    </form>
  );
  return (
    <>
      <Section>Ma facture et mon toit</Section>
      {say("bill_sent")}
      {f.bill ? (
        <>
          <div className="sp-docs"><div className="sp-doc"><div>{f.bill}</div><Chip chip={RECEIVED} /></div></div>
          <details className="expander" style={{ marginTop: ".5rem" }}><summary>Envoyer une autre facture</summary><div>{billForm}</div></details>
        </>
      ) : billForm}

      <div style={{ margin: "1rem 0 .4rem" }}><b>Mon toit</b> <span className="sp-muted">· facultatif : cela évite parfois une visite</span></div>
      {say("roof")}
      {f.roof_360 && <Pano src={`${base}/roof360`} />}
      <div className="sp-docs">
        {f.roof.map((r) => <div className="sp-doc" key={r.label}><div>{r.label}</div><Chip chip={r.received ? RECEIVED : TO_SEND} /></div>)}
      </div>
      <form className="form" onSubmit={submit("roof", "roof")}>
        <Field label="Quelle photo ?"><select name="kind">{f.roof_choices.map((r) => <option key={r.key} value={r.key}>{r.label}</option>)}</select></Field>
        <p className="caption">Photo 360° : debout au milieu du toit, avec un appareil 360° ou le mode « Photo Sphere » du téléphone.
          Côtés : depuis le milieu du toit, tourné vers chaque bord.</p>
        <Field label="Photo du toit"><input name="photo" type="file" accept={PHOTOS} /></Field>
        <button className="btn full">Envoyer la photo</button>
      </form>
    </>
  );
}

export default function Space() {
  const token = new URLSearchParams(useLocation().search).get("t") || "";
  const base = `/api/space/${encodeURIComponent(token)}`;
  const [d, reload, error] = useLoad(base);
  const [notice, setNotice] = useState(null);       // { kind, text, where }
  useTitle(d ? `Mon projet solaire · ${d.company_name}` : "Mon projet solaire", false);

  async function send(path, body, where, files = false) {
    try {
      const answer = await (files ? api.upload(`${base}/${path}`, body) : api.post(`${base}/${path}`, body));
      setNotice(answer.notice ? { kind: answer.kind || "ok", text: answer.notice, where } : null);
      reload();
      return true;
    } catch (e) {
      setNotice({ kind: "bad", text: e.message, where });
      return false;
    }
  }
  // A form of the space: its fields -> the API; the form empties once it worked. Without toBody, the form
  // goes as is, with its photos.
  const submit = (path, where, toBody) => async (e) => {
    e.preventDefault();
    const form = e.currentTarget;
    let body = new FormData(form);
    if (toBody) {
      try { body = toBody(body); } catch (err) { setNotice({ kind: "bad", text: err.message, where }); return; }
    }
    if (await send(path, body, where, !toBody)) form.reset();
  };
  const say = (where) => notice?.where === where && <Alert kind={notice.kind}>{notice.text}</Alert>;

  if (!token || (error && !d)) {
    return <div className="centered"><h1>Ce lien ne marche pas</h1>
      <p>Ce lien ne fonctionne pas. Demandez un nouveau lien à votre installateur.</p></div>;
  }
  if (!d) return null;
  if (d.locked) {
    // The code page: on a wide screen, the installer's panel on the left and the code on the right (as the CRM login).
    return (
      <div className="login-page">
        <aside className="login-side" aria-hidden="true">
          {d.has_logo && <img src={`${base}/logo`} alt="" style={{ width: "160px", marginBottom: ".8rem" }} />}
          <div className="sp-login-name">{d.company_name}</div>
          <div className="login-side-title" style={{ marginTop: ".8rem" }}>Votre projet solaire, suivi pas à pas.</div>
          <ul className="login-side-list">
            <li>L'étape de votre dossier, à tout moment</li>
            <li>Vos papiers envoyés depuis votre téléphone</li>
            <li>Une question ? Votre conseiller vous répond</li>
          </ul>
        </aside>
        <div className="login">
          <div className="login-mobile-brand">
            {d.has_logo && <img src={`${base}/logo`} width="70" alt="" style={{ marginBottom: ".4rem" }} />}
            <div className="sp-brand">{d.company_name}</div>
          </div>
          <div className="sp-login-title login-wide-only">Mon projet solaire</div>
          <div style={{ margin: ".4rem 0 .6rem" }}>Pour protéger vos papiers, entrez votre code d'accès.</div>
          {d.blocked ? <Alert kind="bad">Trop d'essais aujourd'hui. Réessayez demain ou écrivez à {d.advisor}.</Alert> : (
            <form className="form" onSubmit={submit("code", "code", (f) => ({ code: f.get("code") }))}>
              <Field label="Code d'accès"><input name="code" maxLength={4} inputMode="numeric" autoComplete="one-time-code" placeholder="4 chiffres" /></Field>
              <p className="caption">Les 4 derniers chiffres de votre numéro de téléphone.</p>
              <button className="btn primary full">Ouvrir mon espace</button>
              {say("code")}
            </form>
          )}
          {d.whatsapp && <a className="btn full" style={{ marginTop: "1rem" }} href={d.whatsapp} target="_blank" rel="noreferrer">
            Écrire à {d.advisor} sur WhatsApp</a>}
          <div className="sp-muted footer-note">Propulsé par SolarPilot</div>
        </div>
      </div>
    );
  }
  return (
    <div className="centered">
      {d.has_logo && <img src={`${base}/logo`} width="70" alt="" style={{ marginBottom: ".4rem" }} />}
      <div className="sp-brand">{d.company_name}</div>
      <Project d={d} base={base} send={send} submit={submit} say={say} />
      {d.whatsapp && <a className="btn full" style={{ marginTop: "1rem" }} href={d.whatsapp} target="_blank" rel="noreferrer">
        Écrire à {d.advisor} sur WhatsApp</a>}
      <div className="sp-muted footer-note">Propulsé par SolarPilot</div>
    </div>
  );
}

function Project({ d, base, send, submit, say }) {
  const step = d.step;
  return (
    <>
      <div style={{ margin: ".4rem 0 .2rem" }}>Bonjour <b>{d.first_name}</b>, voici où en est votre projet solaire.</div>
      {say("top")}

      {/* my project: the step, what it means, who acts */}
      <div className="card" style={{ margin: ".6rem 0" }}>
        {step.lost ? (
          <><div className="sp-head"><Chip chip={{ text: "Projet arrêté", kind: "neutral" }} /></div>
            <div style={{ marginTop: ".4rem" }}>{step.text}</div></>
        ) : (
          <>
            <div className="sp-head"><b>{step.label}</b><span className="sp-muted sp-right">Étape {step.position} sur {step.total}</span></div>
            <Steps position={step.position} total={step.total} />
            <div style={{ marginTop: ".5rem" }}>{step.text}</div>
            {step.who && <div style={{ marginTop: ".3rem" }}><b>{step.who}</b></div>}
            {step.after && <div className="sp-muted">Ensuite : {step.after}</div>}
          </>
        )}
      </div>

      {/* my bill and my roof: what the installer needs for the study */}
      {d.study_files && <StudyFiles f={d.study_files} base={base} submit={submit} say={say} />}

      {/* my papers: one row per paper, its state, and what to do */}
      {d.papers && (
        <>
          <Section>Mes papiers</Section>
          <div style={{ marginBottom: ".5rem" }}><b>{d.papers.summary}</b></div>
          <div className="sp-docs">
            {d.papers.rows.map((r) => (
              <div className="sp-doc" key={r.label}>
                <div><div>{r.label}</div>{r.hint && <div className="sp-muted">{r.hint}</div>}</div>
                <Chip chip={r.chip} />
              </div>
            ))}
          </div>
          {say("docs")}
          <form className="form" onSubmit={submit("paper", "docs")}>
            <Field label="Quel papier ?"><select name="doc_type">{d.papers.choices.map((p) => <option key={p.key} value={p.key}>{p.label}</option>)}</select></Field>
            <Field label="Photo ou PDF"><input name="file" type="file" accept={FILE_TYPES} /></Field>
            <button className="btn primary full">Envoyer</button>
          </form>
        </>
      )}

      {/* my study: the devis published by the installer; accept it while it waits */}
      {d.study && (
        <>
          <Section>Mon étude</Section>
          <div className="card">
            <div className="sp-muted">Installation conseillée</div>
            <div style={{ marginBottom: ".6rem" }}><b>{d.study.system}</b></div>
            <Kpis tiles={d.study.tiles} />
            <div className="stack">
              {d.study.has_pdf && <a className="btn full" href={`${base}/offer.pdf`} download="devis_solaire.pdf">Télécharger mon devis</a>}
              {d.study.can_accept && (
                <Menu label="J'accepte ce devis" full>
                  {(close) => (
                    <>
                      <p>{d.advisor} vous contacte ensuite pour signer le contrat PROSOL et préparer vos papiers.</p>
                      <button type="button" className="btn primary full" onClick={() => { close(); send("accept", {}, "top"); }}>
                        Confirmer : j'accepte ce devis</button>
                    </>
                  )}
                </Menu>
              )}
            </div>
          </div>
        </>
      )}

      {d.after && <After a={d.after} d={d} submit={submit} say={say} />}

      {/* questions: simple ones answered at once, the others go to the advisor */}
      <Section>Une question ?</Section>
      {d.messages.length > 0 && (
        <div className="sp-msgs">
          {d.messages.map((m, i) => <div key={i} className={`sp-msg${m.mine ? " me" : ""}`}><div className="sp-msg-meta">{m.meta}</div>{m.body}</div>)}
        </div>
      )}
      {say("question")}
      <form className="form" onSubmit={submit("question", "question", (f) => {
        if (!String(f.get("text")).trim()) throw new Error("Écrivez votre question.");
        return { text: f.get("text") };
      })}>
        <Field label="Votre question (français ou darija)"><textarea name="text" rows={3} maxLength={1000} /></Field>
        <button className="btn full">Envoyer ma question</button>
      </form>
    </>
  );
}

// After installation: savings, a problem, a review, a neighbour.
function After({ a, d, submit, say }) {
  return (
    <>
      <Section>Vos économies</Section>
      {say("bill")}
      {a.savings.length > 0 && <><Kpis tiles={a.savings} />
        <p className="caption">Comparez des factures de la même saison : on consomme plus en été et en hiver.</p></>}
      <form className="form" onSubmit={submit("bill-after", "bill")}>
        <Field label="Montant de votre dernière facture STEG (DT)"><input name="amount" type="number" min="0" max="100000" step="any" placeholder="Ex. : 18" /></Field>
        <Field label="Photo de la facture (facultatif)"><input name="photo" type="file" accept={FILE_TYPES} /></Field>
        <button className="btn full">Enregistrer ma facture</button>
      </form>

      <Section>Signaler un problème</Section>
      {say("problem")}
      {a.problems.length > 0 && (
        <div className="sp-docs" style={{ marginBottom: ".5rem" }}>
          {a.problems.map((p, i) => <div className="sp-doc" key={i}><div><div>{p.text}</div><div className="sp-muted">{p.details}</div></div><Chip chip={p.chip} /></div>)}
        </div>
      )}
      <form className="form" onSubmit={submit("problem", "problem")}>
        <Field label="Quel problème ?"><select name="kind">{a.problem_kinds.map((k) => <option key={k}>{k}</option>)}</select></Field>
        <Field label="Décrivez le problème"><textarea name="text" rows={3} maxLength={500} /></Field>
        <Field label="Photo (facultatif)"><input name="photo" type="file" accept={FILE_TYPES} /></Field>
        <button className="btn full">Signaler le problème</button>
      </form>

      <Section>Votre avis</Section>
      {say("review")}
      {a.review && (
        <div className="sp-docs" style={{ marginBottom: ".5rem" }}>
          <div className="sp-doc"><div><div>{"★".repeat(a.review.stars)}</div><div className="sp-muted">{a.review.text}</div></div><Chip chip={a.review.chip} /></div>
        </div>
      )}
      <form className="form" onSubmit={submit("review", "review", (f) => ({ stars: Number(f.get("stars")), text: f.get("text") }))}>
        <p className="caption">Votre avis aide d'autres familles. Il paraît sur le site de {d.company_name} après validation,
          signé de votre prénom, de l'initiale de votre nom et de votre ville.</p>
        <div className="radios" role="radiogroup" aria-label="Votre note">
          {[5, 4, 3, 2, 1].map((n) => (
            <label key={n}><input type="radio" name="stars" value={n} defaultChecked={n === 5} />
              <span aria-label={`${n} sur 5`}>{"★".repeat(n) + "☆".repeat(5 - n)}</span></label>
          ))}
        </div>
        <Field label="En quelques mots (facultatif)"><textarea name="text" rows={3} maxLength={300} /></Field>
        <button className="btn full">{a.review ? "Modifier mon avis" : "Envoyer mon avis"}</button>
      </form>

      <Section>Recommandez-nous à un voisin</Section>
      {say("referral")}
      <form className="form" onSubmit={submit("referral", "referral", (f) => ({
        name: f.get("name"), phone: f.get("phone"), agreed: f.get("agreed") === "on",
      }))}>
        <p className="caption">Un voisin intéressé par le solaire ? {d.advisor} l'appelle pour une étude gratuite.</p>
        <div className="pair">
          <Field label="Nom du voisin"><input name="name" maxLength={80} /></Field>
          <Field label="Son téléphone"><input name="phone" maxLength={20} inputMode="tel" placeholder="22 123 456" /></Field>
        </div>
        <label className="check"><input type="checkbox" name="agreed" />Mon voisin est d'accord pour être appelé par {d.company_name}.</label>
        <button className="btn full">Envoyer</button>
      </form>
    </>
  );
}
