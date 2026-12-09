// Réglages. The responsable: 4 tabs (company, website, team, account). A salesperson: only "Mon compte".
import { useState } from "react";
import { api, useLoad, useTitle } from "../api.js";
import { Alert, Field, Loading, Menu, Section, Tabs, clearFiles } from "../ui.jsx";

export default function Settings() {
  const [s, reload, error] = useLoad("/api/settings");
  const [notice, setNotice] = useState(null);       // { kind, text, where }
  useTitle(s && !s.me.is_owner ? "Mon compte" : "Réglages");
  if (error && !s) return <Alert kind="bad">{error}</Alert>;
  if (!s) return <Loading />;

  // One form sent; its answer is shown next to it. True when it worked.
  async function send(request, where) {
    try {
      const answer = await request;
      setNotice({ kind: "ok", text: answer.notice, where });
      reload();
      return true;
    } catch (e) {
      setNotice({ kind: "bad", text: e.message, where });
      return false;
    }
  }
  const say = (where) => notice?.where === where && <Alert kind={notice.kind}>{notice.text}</Alert>;
  const props = { s, send, say };

  if (!s.me.is_owner) return <><h1>Mon compte</h1><Account {...props} /></>;
  return (
    <>
      <h1>Réglages</h1>
      <Tabs labels={["Entreprise", "Site", "Équipe", "Compte"]} render={(i) => [
        <Company key="c" {...props} />, <Site key="s" {...props} />, <Team key="t" {...props} />, <Account key="a" {...props} />][i]} />
    </>
  );
}

// A form with files: sent as is, its file fields emptied once saved.
const upload = (url, where, send) => async (e) => {
  e.preventDefault();
  const form = e.currentTarget;
  if (await send(api.upload(url, new FormData(form)), where)) clearFiles(form);
};

function Company({ s, send, say }) {
  const c = s.company;
  return (
    <>
      <form className="form" onSubmit={upload("/api/settings/company", "company", send)}>
        <Field label="Nom de l'entreprise"><input name="company_name" maxLength={80} defaultValue={c.company_name} /></Field>
        <Field label="Téléphone (WhatsApp)"><input name="phone" maxLength={20} inputMode="tel" defaultValue={c.phone} /></Field>
        <Field label="Logo (PNG ou JPG)"><input name="logo" type="file" accept="image/png,image/jpeg" /></Field>
        <Field label="Nom du conseiller montré aux clients">
          <input name="advisor_name" maxLength={80} defaultValue={c.advisor_name} placeholder="Ex. : Sami, votre conseiller" /></Field>
        <Section>Prix et matériel</Section>
        <div className="pair">
          <Field label="Prix installé par kWc (DT)"><input name="price_per_kwp_dt" type="number" min="500" step="any" required defaultValue={c.price_per_kwp_dt} /></Field>
          <Field label="Marge (%)"><input name="margin" type="number" min="0" max="100" step="any" required defaultValue={c.margin} /></Field>
        </div>
        <div className="pair">
          <Field label="Puissance d'un panneau (W)"><input name="panel_watt" type="number" min="100" max="800" step="1" required defaultValue={c.panel_watt} /></Field>
          <Field label="Gouvernorat">
            <select name="region" defaultValue={c.region}>{s.regions.map((r) => <option key={r}>{r}</option>)}</select></Field>
        </div>
        <Section>Aide automatique (IA)</Section>
        <label className="switch"><input type="checkbox" name="ai_document_check" defaultChecked={c.ai_document_check} />
          Vérifier avec l'IA les papiers envoyés par les clients</label>
        <p className="caption">Les papiers (CIN, contrat...) sont alors envoyés à Google Gemini. Avec l'offre gratuite, Google peut
          utiliser ces données : activez-la seulement avec des documents d'exemple, ou avec l'offre payante. Vous gardez toujours
          le dernier mot.</p>
        <button className="btn primary full">Enregistrer</button>
      </form>
      {say("company")}
      {s.logo && <img src={s.logo} width="120" alt="Logo de l'entreprise" />}
      <p className="caption">{s.yield_text}</p>

      <Section>Supprimer les vieux documents</Section>
      <p className="caption">{s.retention_text}</p>
      <button type="button" className="btn" onClick={() => send(api.post("/api/settings/purge"), "purge")}>Supprimer maintenant</button>
      {say("purge")}
    </>
  );
}

function Site({ s, send, say }) {
  const w = s.site;
  return (
    <>
      <p className="caption">Votre site : <a href={w.url} target="_blank" rel="noreferrer">{w.url}</a> · Le logo se change dans
        « Entreprise ». Les chiffres (installations, économie moyenne) et les avis publiés viennent du CRM.</p>
      <form className="form" onSubmit={upload("/api/settings/site", "site", send)}>
        <div className="trio">
          <Field label="Couleur principale (boutons)"><input name="site_color" type="color" defaultValue={w.site_color} /></Field>
          <Field label="Couleur du bandeau"><input name="site_color2" type="color" defaultValue={w.site_color2} /></Field>
          <Field label="Années d'expérience (0 : caché)"><input name="site_years" type="number" min="0" max="80" step="1" defaultValue={w.site_years} /></Field>
        </div>
        <Field label="Phrase d'accueil"><input name="site_tagline" maxLength={200} defaultValue={w.site_tagline} /></Field>
        <Field label="Qui sommes-nous"><textarea name="site_about" rows={4} maxLength={3000} defaultValue={w.site_about} /></Field>
        <Field label="Comment nous travaillons (une étape par ligne : « Titre : explication »)">
          <textarea name="site_steps" rows={6} maxLength={3000} defaultValue={w.site_steps} /></Field>
        <Field label="Nos services (un par ligne : « Titre : explication »)">
          <textarea name="site_services" rows={6} maxLength={3000} defaultValue={w.site_services} /></Field>
        <Field label="Zone d'intervention (séparée par des virgules)">
          <input name="site_zone" maxLength={300} defaultValue={w.site_zone} placeholder="Ex. : Sousse, Monastir, Mahdia" /></Field>
        <Field label={`Photos de vos installations (${s.max_photos} maximum, remplacent les anciennes)`}>
          <input name="photos" type="file" multiple accept="image/png,image/jpeg,image/webp" /></Field>
        <p className="caption">{w.photos} photo(s) sur le site aujourd'hui.</p>
        <button className="btn primary full">Enregistrer</button>
      </form>
      {say("site")}
    </>
  );
}

function Team({ s, send, say }) {
  return (
    <>
      <p className="caption">Chaque personne entre avec son nom et son mot de passe. Le responsable a accès à tout ; un commercial
        travaille sur les clients et les devis, sans accès aux réglages.</p>
      {say("team")}
      {s.team.map((m) => (
        <div className="card card-row" key={m.id}>
          <div className="grow"><b>{m.name}</b> · {m.role}{m.me && " (vous)"}{!m.active && <span className="muted"> · désactivé</span>}</div>
          {!m.me && (
            <div className="row-actions">
              <Menu label="Mot de passe">
                {(close) => (
                  <form onSubmit={async (e) => {
                    e.preventDefault();
                    const password = new FormData(e.currentTarget).get("password");
                    if (await send(api.post(`/api/team/${m.id}/password`, { password }), "team")) close();
                  }}>
                    <Field label="Nouveau mot de passe"><input name="password" type="password" autoComplete="new-password" /></Field>
                    <button className="btn">Enregistrer</button>
                  </form>
                )}
              </Menu>
              <button type="button" className="btn" onClick={() => send(api.post(`/api/team/${m.id}/active`, { active: !m.active }), "team")}>
                {m.active ? "Désactiver" : "Réactiver"}</button>
            </div>
          )}
        </div>
      ))}
      <form className="form" onSubmit={async (e) => {
        e.preventDefault();
        const form = e.currentTarget;
        const f = new FormData(form);
        if (await send(api.post("/api/team", { name: f.get("name"), role: f.get("role"), password: f.get("password") }), "add")) form.reset();
      }}>
        <p><b>Ajouter une personne</b></p>
        <div className="pair">
          <Field label="Nom"><input name="name" maxLength={80} placeholder="Ex. : Sami" /></Field>
          <Field label="Rôle"><select name="role" defaultValue="sales">{s.roles.map((r) => <option key={r.key} value={r.key}>{r.label}</option>)}</select></Field>
        </div>
        <Field label="Mot de passe provisoire (6 caractères minimum)"><input name="password" type="password" autoComplete="new-password" /></Field>
        <p className="caption">La personne pourra le changer dans « Compte ».</p>
        <button className="btn">Ajouter</button>
      </form>
      {say("add")}
    </>
  );
}

function Account({ s, send, say }) {
  return (
    <>
      <p className="caption">{s.me.name} · {s.me.role}</p>
      <form className="form" onSubmit={async (e) => {
        e.preventDefault();
        const form = e.currentTarget;
        const f = new FormData(form);
        if (await send(api.post("/api/account/password", { current: f.get("current"), new: f.get("new") }), "account")) form.reset();
      }}>
        <Field label="Mot de passe actuel"><input name="current" type="password" autoComplete="current-password" /></Field>
        <Field label="Nouveau mot de passe (6 caractères minimum)"><input name="new" type="password" autoComplete="new-password" /></Field>
        <button className="btn">Changer mon mot de passe</button>
      </form>
      {say("account")}
      <button type="button" className="btn" onClick={async () => {
        await api.post("/api/logout");
        window.dispatchEvent(new Event("sp:logout"));
      }}>Se déconnecter</button>
    </>
  );
}
