// Tableau de bord: is the business moving, and where are files stuck. Read only.
// A salesperson sees their own customers; the responsable sees the whole company and the team.
import { useState } from "react";
import { useLoad, useTitle } from "../api.js";
import { Bars, Chip, CustomerRow, Kpis, Loading, Section, Table, Tabs } from "../ui.jsx";

const PERIODS = [["30 jours", 30], ["90 jours", 90], ["12 mois", 365]];

export default function Dashboard() {
  useTitle("Tableau de bord");
  const [days, setDays] = useState(30);
  const [d] = useLoad(`/api/dashboard?days=${days}`);

  const overview = () => (
    <div className="cols c11">
      <div>
        <Section>Où en sont les clients</Section>
        <Bars rows={d.pipeline} unit="clients" />
        <p className="caption pre" style={{ marginTop: ".6rem" }}>{d.waiting}</p>
      </div>
      <div>
        <Section>À débloquer</Section>
        {!d.stuck.length && <Chip chip={{ text: "Aucun dossier bloqué", kind: "ok" }} />}
        {d.stuck.map((group) => (
          <details className="expander" key={group.title}>
            <summary>{group.title}</summary>
            <div>{group.rows.map((r) => <CustomerRow key={r.id} row={r} />)}</div>
          </details>
        ))}
      </div>
    </div>
  );

  const details = () => (
    <>
      <div className="cols c11">
        <div>
          <Section>D'où viennent les clients</Section>
          {d.sources.length ? <Table headers={["Source", "Contacts", "Devis", "Signés"]} rows={d.sources} />
            : <p className="caption">Rien sur cette période.</p>}
          <Section>Pourquoi on perd des clients</Section>
          {d.losses.length ? <Bars rows={d.losses} unit="clients" /> : <p className="caption">Aucun client perdu sur cette période.</p>}
        </div>
        <div>
          {d.team.length > 0 && <><Section>Équipe</Section>
            <Table headers={["Commercial", "Contacts", "Devis", "Signés", "Montant"]} rows={d.team} /></>}
          {d.delays.length > 0 && <><Section>Délais moyens (12 derniers mois)</Section>
            <Table headers={["Étapes", "Jours", "Dossiers"]} rows={d.delays} /></>}
        </div>
      </div>
      <p className="caption" style={{ marginTop: "1rem" }}>Signés : clients passés à « Signé » sur la période. Montant : prix de leur dernier devis.</p>
    </>
  );

  return (
    <>
      <h1>Tableau de bord</h1>
      <div className="radios" role="radiogroup" aria-label="Période">
        {PERIODS.map(([label, n]) => (
          <label key={n}><input type="radio" name="period" checked={days === n} onChange={() => setDays(n)} />{label}</label>
        ))}
      </div>
      {!d ? <Loading /> : (
        <>
          <Kpis tiles={d.kpis} />
          <p className="caption">{d.caption}</p>
          <Tabs labels={["Vue d'ensemble", "Détails"]} render={(i) => (i === 0 ? overview() : details())} />
        </>
      )}
    </>
  );
}
