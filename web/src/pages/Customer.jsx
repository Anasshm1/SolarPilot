// Customer page: who, the step and the next move first; then documents, messages, history, details.
import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api, useLoad, useTitle } from "../api.js";
import { Alert, Chip, DoneMenu, Field, Loading, Menu, Pano, Steps, Tabs } from "../ui.jsx";

const localToday = () => {
  const now = new Date();
  return new Date(now.getTime() - now.getTimezoneOffset() * 60000).toISOString().slice(0, 10);
};

export default function Customer() {
  const { id } = useParams();
  const [c, reload, error] = useLoad(`/api/customers/${id}`);
  const [notice, setNotice] = useState(null);       // { kind, text, where, ... }
  useTitle(c ? c.name : "Client");
  if (error && !c) return <Alert kind="bad">{error}</Alert>;
  if (!c) return <Loading />;

  // One action on this file, then a fresh copy of it. True when it worked. An error shows at `where`.
  async function act(url, body, done, method = "post", where = "stage") {
    try {
      const answer = await api[method](url, body);
      setNotice(done ? done(answer) : null);
      reload();
      return true;
    } catch (e) {
      setNotice({ kind: "bad", text: e.message, where });
      return false;
    }
  }
  const say = (where) => notice?.where === where && <Alert kind={notice.kind}>{notice.text}</Alert>;
  const s = c.stage;

  return (
    <>
      <h1>{c.name}</h1>
      <div className="sp-row-title" style={{ fontWeight: 400 }}>{c.facts} <Chip chip={c.temperature} /></div>
      {c.project && <p className="caption">Projet : {c.project}</p>}
      <div className="cols c56" style={{ marginTop: "1rem" }}>
        <div>
          {c.tel && (
            <div className="pair">
              <a className="btn" href={c.tel}>Appeler</a>
              <a className="btn" href={c.whatsapp} target="_blank" rel="noreferrer">WhatsApp</a>
            </div>
          )}
          {c.tel && !c.reachable && <p className="caption" style={{ color: "#991B1B" }}>Ce PC n'est connecté à aucun
            réseau : le lien de l'espace client ne s'ouvrira pas sur le téléphone du client.</p>}

          {/* the step and the next move */}
          <div className="card">
            {s.key === "lost" ? (
              <div className="sp-head"><Chip chip={{ text: "Perdu", kind: "bad" }} />
                <span className="sp-muted">depuis {s.days} j{s.lost_reason ? ` (${s.lost_reason})` : ""}</span></div>
            ) : (
              <>
                <div className="sp-head"><b>{s.label}</b><span className="sp-muted">depuis {s.days} j</span>
                  <span className="sp-muted sp-right">Étape {s.position} sur {s.total}</span></div>
                <Steps position={s.position} total={s.total} labels={s.labels} />
              </>
            )}
            <div className="stack">
              {s.key === "contact" && <Link className="btn primary full" to={`/devis?client=${c.id}`}>Faire un devis</Link>}
              {s.next && <button type="button" className="btn primary full" onClick={() => act(`/api/customers/${c.id}/stage`,
                { action: "next" }, (a) => ({ kind: "ok", text: `Étape passée à « ${a.label} ».`, where: "stage", news: true }))}>
                Passer à « {s.next} »</button>}
              {s.key === "lost" && <button type="button" className="btn primary full"
                onClick={() => act(`/api/customers/${c.id}/stage`, { action: "reopen" })}>Reprendre ce client</button>}
              {c.done && <DoneMenu customerId={c.id} kind={c.done.kind} label={c.done.label} onDone={reload} full />}
              {c.can_lose && (
                <Menu label="Marquer comme perdu" quiet>
                  {(close) => (
                    <form onSubmit={(e) => {
                      e.preventDefault();
                      close();
                      act(`/api/customers/${c.id}/stage`, { action: "lost", reason: new FormData(e.currentTarget).get("reason") });
                    }}>
                      <Field label="Raison"><select name="reason">{c.lost_reasons.map((r) => <option key={r}>{r}</option>)}</select></Field>
                      <button className="btn">Confirmer</button>
                    </form>
                  )}
                </Menu>
              )}
            </div>
          </div>
          {say("stage")}
          {notice?.news && c.whatsapp && <a className="btn primary full" href={c.whatsapp} target="_blank" rel="noreferrer">
            Prévenir {c.first_name} sur WhatsApp</a>}

          {/* devis */}
          {c.offer ? (
            <div style={{ marginTop: ".8rem" }}>
              <p><span className="sp-muted">Devis</span> <b>{c.offer.system}</b> · {c.offer.price} · économie <b>{c.offer.savings}</b>{" "}
                <Chip chip={c.offer.published ? { text: "Publié dans l'espace", kind: "ok" } : { text: "Pas encore publié", kind: "neutral" }} /></p>
              {!c.offer.published && <button type="button" className="btn primary full" onClick={() => act(`/api/customers/${c.id}/publish`, {},
                () => ({ kind: "ok", text: "Étude publiée : le client la voit dans son espace.", where: "offer" }))}>
                Publier dans l'espace client</button>}
              {say("offer")}
              {notice?.where === "offer" && c.publish_whatsapp && <a className="btn full" href={c.publish_whatsapp}
                target="_blank" rel="noreferrer">Prévenir {c.first_name} sur WhatsApp</a>}
              <div className="pair" style={{ marginTop: ".5rem" }}>
                {c.offer.has_pdf ? <a className="btn" href={`/api/customers/${c.id}/offer.pdf`} download>Télécharger</a> : <span />}
                <Link className="btn" to={`/devis?client=${c.id}`}>Nouveau devis</Link>
              </div>
            </div>
          ) : s.key !== "contact" && (
            <><p className="caption" style={{ marginTop: ".8rem" }}>Pas encore de devis.</p><Link className="btn" to={`/devis?client=${c.id}`}>Faire un devis</Link></>
          )}

          {/* reminder, problems, review */}
          {c.next_action && (
            <div className="card card-row" style={{ marginTop: ".8rem" }}>
              <div className="grow">
                <div className="sp-muted">Prochaine action</div>
                <div><b>{c.next_action.text}</b>{c.next_action.date && ` · ${c.next_action.date}`}{" "}
                  {c.next_action.late && <Chip chip={{ text: "En retard", kind: "bad" }} />}</div>
              </div>
              <DoneMenu customerId={c.id} kind="reminder" label="C'est fait" onDone={reload} />
            </div>
          )}
          {c.problems.map((p) => (
            <div className="card" key={p.id}>
              <p><b>Problème signalé : {p.kind}</b> · {p.date}</p>
              <p>{p.text}</p>
              {p.photo === "image" && <img src={`/api/customers/${c.id}/problems/${p.id}/photo`} width="320" alt={`Photo : ${p.kind}`} />}
              {p.photo === "pdf" && <p><a className="btn" href={`/api/customers/${c.id}/problems/${p.id}/photo`} target="_blank" rel="noreferrer">Ouvrir la photo</a></p>}
              <button type="button" className="btn primary" onClick={() => act(`/api/customers/${c.id}/problems/${p.id}/solve`)}>Problème réglé</button>
            </div>
          ))}
          {c.review && (
            <div className="card">
              <p><b>Avis du client : {"★".repeat(c.review.stars)}{"☆".repeat(5 - c.review.stars)}</b> · {c.review.status_text}</p>
              {c.review.text && <p>{c.review.text}</p>}
              <p className="caption">Signé sur le site : {c.review.signed_as}</p>
              <div className="pair">
                {c.review.status !== "shown" ? <button type="button" className="btn primary"
                  onClick={() => act(`/api/customers/${c.id}/review`, { status: "shown" })}>Publier sur le site</button> : <span />}
                {c.review.status !== "hidden" && <button type="button" className="btn"
                  onClick={() => act(`/api/customers/${c.id}/review`, { status: "hidden" })}>
                  {c.review.status === "new" ? "Ne pas publier" : "Retirer du site"}</button>}
              </div>
            </div>
          )}
          <details className="expander">
            <summary>Ajouter un rappel</summary>
            <div>
              <form onSubmit={async (e) => {
                e.preventDefault();
                const form = e.currentTarget;
                const f = new FormData(form);
                if (await act(`/api/customers/${c.id}/next-action`, { text: f.get("text"), when: f.get("when") })) form.reset();
              }}>
                <Field label="Prochaine action"><input name="text" maxLength={200} placeholder="Ex. : appeler pour fixer la visite" /></Field>
                <Field label="Date"><input name="when" type="date" defaultValue={localToday()} /></Field>
                <button className="btn">Ajouter le rappel</button>
              </form>
            </div>
          </details>
        </div>

        {/* papers and talk */}
        <div>
          <Tabs labels={[`Documents ${c.documents.valid}/${c.documents.required}`, c.waiting ? `Messages (${c.waiting})` : "Messages",
            "Historique", "Infos"]} render={(i) => [
            <Documents key="d" c={c} act={act} say={say} />, <Messages key="m" c={c} act={act} />,
            <History key="h" c={c} act={act} />, <Info key="i" c={c} act={act} />][i]} />
        </div>
      </div>
    </>
  );
}

function Documents({ c, act, say }) {
  const d = c.documents;
  const file = (docId) => `/api/customers/${c.id}/documents/${docId}/file`;
  return (
    <>
      <p><b>Dossier PROSOL : {d.valid}/{d.required} documents validés</b></p>
      <div className="sp-docs">
        {d.rows.map((r) => <div className="sp-doc" key={r.label}><span>{r.label}</span><Chip chip={r.chip} /></div>)}
      </div>
      <p className="caption" style={{ marginTop: ".5rem" }}>Liste officielle de la STEG (PROSOL Elec Économique, octobre 2025).
        {d.extras && ` Autres pièces : ${d.extras}.`}</p>
      {d.complete_hint && <Alert>Tous les documents sont validés : passez à « Dossier complet ».</Alert>}
      {d.valid === 0 ? <p className="caption">Le dossier pour la STEG se prépare dès qu'un document est validé.</p>
        : <a className={`btn${d.valid === d.required ? " primary" : ""}`} href={`/api/customers/${c.id}/dossier.zip`}>
          Préparer le dossier pour la STEG</a>}
      {d.roof.length > 0 && (
        <>
          <p style={{ marginTop: ".8rem" }}><b>Toit du client</b></p>
          {d.roof.filter((r) => r.pano).map((r) => <Pano key={r.id} src={`/api/customers/${c.id}/documents/${r.id}/pano`} height={280} />)}
          <div className="pair">
            {d.roof.filter((r) => !r.pano).map((r) => <figure key={r.id}><img src={file(r.id)} alt={r.label} /><figcaption className="caption">{r.label}</figcaption></figure>)}
          </div>
        </>
      )}
      {d.to_review.map((doc) => (
        <div className="card doc-review" key={doc.id} style={{ marginTop: ".6rem" }}>
          <p><b>{doc.title} : {doc.label}</b> · envoyé par {doc.who}</p>
          {doc.notes && <p className="caption">{doc.notes}</p>}
          {doc.pdf ? <p><a className="btn" href={file(doc.id)} target="_blank" rel="noreferrer">Ouvrir le document</a></p>
            : <img src={file(doc.id)} alt={doc.label} />}
          <div className="pair">
            <button type="button" className={`btn${doc.by_ai ? "" : " primary"}`}
              onClick={() => act(`/api/customers/${c.id}/documents/${doc.id}/review`, { ok: true })}>
              {doc.by_ai ? "Accepter quand même" : "Accepter"}</button>
            <button type="button" className="btn" onClick={() => act(`/api/customers/${c.id}/documents/${doc.id}/review`, { ok: false })}>
              Refuser</button>
          </div>
        </div>
      ))}
      <form className="form" style={{ marginTop: ".8rem" }} onSubmit={async (e) => {
        e.preventDefault();
        const form = e.currentTarget;
        if (await act(`/api/customers/${c.id}/documents`, new FormData(form),
          () => ({ kind: "ok", text: "Document ajouté au dossier.", where: "upload" }), "upload", "upload")) form.reset();
      }}>
        <Field label="Ajouter un document">
          <select name="doc_type">{d.types.map((t) => <option key={t.key} value={t.key}>{t.label}</option>)}</select></Field>
        <Field label="Fichier"><input name="file" type="file" accept="image/jpeg,image/png,image/webp,application/pdf" /></Field>
        <button className="btn">Ajouter au dossier</button>
      </form>
      {say("upload")}
    </>
  );
}

function Messages({ c, act }) {
  const [sent, setSent] = useState(null);
  return (
    <>
      {!c.messages.length ? <p className="caption">Aucun message. Le client peut écrire depuis son espace.</p> : (
        <div className="sp-msgs">
          {c.messages.map((m, i) => (
            <div key={i} className={`sp-msg${m.mine ? " me" : ""}`}>
              <div className="sp-msg-meta">{m.meta}{m.needs && <> <Chip chip={{ text: "À répondre", kind: "action" }} /></>}</div>
              {m.body}
            </div>
          ))}
        </div>
      )}
      <form className="form" onSubmit={async (e) => {
        e.preventDefault();
        const form = e.currentTarget;
        const text = new FormData(form).get("text");
        if (await act(`/api/customers/${c.id}/messages`, { text }, (a) => { setSent(a.whatsapp); return null; })) form.reset();
      }}>
        <Field label="Votre réponse"><textarea name="text" rows={3} maxLength={1000} /></Field>
        <button className="btn primary">Répondre</button>
      </form>
      {sent && <a className="btn" href={sent} target="_blank" rel="noreferrer">Envoyer aussi la réponse sur WhatsApp</a>}
    </>
  );
}

function History({ c, act }) {
  return (
    <>
      <form className="form" onSubmit={async (e) => {
        e.preventDefault();
        const form = e.currentTarget;
        if (await act(`/api/customers/${c.id}/notes`, { text: new FormData(form).get("text") })) form.reset();
      }}>
        <Field label="Ajouter une note"><input name="text" maxLength={1000} placeholder="Ex. : visite faite, toit en terrasse" /></Field>
        <button className="btn">Ajouter</button>
      </form>
      <div className="timeline">
        {c.timeline.map((t, i) => <p key={i}><span className="muted">{t.when}</span> {t.text}{t.actor && ` · ${t.actor}`}</p>)}
      </div>
    </>
  );
}

function Info({ c, act }) {
  const i = c.info;
  return (
    <>
      <form className="form" onSubmit={(e) => {
        e.preventDefault();
        act(`/api/customers/${c.id}`, Object.fromEntries(new FormData(e.currentTarget)), null, "put");
      }}>
        <Field label="Nom"><input name="name" defaultValue={i.name} maxLength={80} /></Field>
        <Field label="Téléphone"><input name="phone" defaultValue={i.phone} maxLength={20} inputMode="tel" /></Field>
        <Field label="Adresse"><input name="address" defaultValue={i.address} maxLength={200} /></Field>
        <Field label="Référence STEG"><input name="steg_ref" defaultValue={i.steg_ref} maxLength={40} /></Field>
        <div className="pair">
          <Field label="Commercial">
            <select name="salesperson" defaultValue={i.salesperson}>{i.team.map((n) => <option key={n} value={n}>{n || "Non attribué"}</option>)}</select>
          </Field>
          <Field label="Source">
            <select name="source" defaultValue={i.sources.includes(i.source) ? i.source : ""}>
              {i.sources.map((s) => <option key={s} value={s}>{s || "—"}</option>)}</select>
          </Field>
        </div>
        <button className="btn">Enregistrer</button>
      </form>
      <p><b>Espace client</b></p>
      <p className="caption">Lien privé, à ne partager qu'avec ce client : <a href={c.space.link} target="_blank" rel="noreferrer">ouvrir
        l'espace client</a>{c.space.code && ` · code d'accès : ${c.space.code}`}</p>
      {!c.space.code && <p className="caption">Ajoutez un téléphone pour protéger l'espace client par un code.</p>}
      {c.space.whatsapp && <a className="btn" href={c.space.whatsapp} target="_blank" rel="noreferrer">Envoyer le lien sur WhatsApp</a>}
    </>
  );
}
