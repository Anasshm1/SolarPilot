// One account per person. On first use, the responsable creates their account here.
import { useState } from "react";
import { api, useTitle } from "../api.js";
import { Alert, Field, Logo } from "../ui.jsx";

export default function Login({ session, onDone }) {
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const first = session.first_use;
  useTitle(first ? "Créer votre compte" : "Connexion");

  async function submit(e) {
    e.preventDefault();
    const f = new FormData(e.currentTarget);
    setBusy(true);
    setError("");
    try {
      if (first) {
        await api.post("/api/first-account", { name: f.get("name"), password: f.get("password"), again: f.get("again") });
      } else {
        await api.post("/api/login", { member_id: Number(f.get("member")), password: f.get("password") });
      }
      onDone();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="login-page">
    {/* Shown on wide screens only: on a phone the form alone fills the screen. */}
    <aside className="login-side" aria-hidden="true">
      <div className="sp-login-head">
        <Logo />
        <div><div className="sp-login-name">SolarPilot</div><div className="sp-muted">CRM des installateurs solaires</div></div>
      </div>
      <div className="login-side-title">Chaque dossier PROSOL suivi, du devis au paiement.</div>
      <ul className="login-side-list">
        <li>Le travail du jour, en un coup d'œil</li>
        <li>La facture STEG lue en quelques secondes</li>
        <li>Chaque client suit son dossier sur son téléphone</li>
      </ul>
    </aside>
    <div className="login">
      <div className="sp-login-head">
        <Logo />
        <div><div className="sp-login-name">SolarPilot</div><div className="sp-muted">CRM des installateurs solaires</div></div>
      </div>
      <div className="sp-login-title">{first ? "Créer votre compte" : "Connexion"}</div>
      <div className="sp-muted">Espace équipe · {session.company_name}</div>
      <Alert kind="info">{session.reason}</Alert>
      {first && <p className="caption" style={{ marginTop: ".6rem" }}>Première utilisation : ce compte sera celui du
        responsable. Vous ajouterez ensuite votre équipe dans Réglages.</p>}
      <form className="form" onSubmit={submit}>
        {first ? (
          <>
            <Field label="Votre nom"><input name="name" maxLength={80} autoComplete="name" /></Field>
            <Field label="Mot de passe (6 caractères minimum)"><input name="password" type="password" autoComplete="new-password" /></Field>
            <Field label="Le même mot de passe"><input name="again" type="password" autoComplete="new-password" /></Field>
          </>
        ) : (
          <>
            <Field label="Votre compte">
              <select name="member">{session.accounts.map((a) => <option key={a.id} value={a.id}>{a.label}</option>)}</select>
            </Field>
            <Field label="Mot de passe"><input name="password" type="password" autoComplete="current-password" /></Field>
          </>
        )}
        <button className="btn primary full" disabled={busy}>{first ? "Créer le compte" : "Se connecter"}</button>
        <Alert kind="bad">{error}</Alert>
      </form>
      {!first && <p className="caption">Mot de passe oublié ? Le responsable peut vous en donner un nouveau dans
        Réglages &gt; Équipe.</p>}
      <div className="sp-login-foot">Session fermée automatiquement après 12 heures.</div>
    </div>
    </div>
  );
}
