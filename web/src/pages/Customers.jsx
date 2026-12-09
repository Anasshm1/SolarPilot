// All clients: find one fast (search, step, mine), the hottest and most urgent first.
import { useEffect, useState } from "react";
import { useOutletContext } from "react-router-dom";
import { useLoad, useTitle } from "../api.js";
import { CustomerRow, NewContactForm } from "../ui.jsx";

const KEY = "sp_clients_filters";   // the filters stay set when you open a client and come back

function savedFilters() {
  try { return JSON.parse(sessionStorage.getItem(KEY)) || null; } catch { return null; }
}

export default function Customers() {
  useTitle("Clients");
  const { session } = useOutletContext();
  const saved = savedFilters() || { search: "", stage: "all", mine: !session.member.is_owner };
  const [search, setSearch] = useState(saved.search);
  const [stage, setStage] = useState(saved.stage);
  const [mine, setMine] = useState(saved.mine);
  const [showNew, setShowNew] = useState(false);
  const [opts] = useLoad("/api/options");
  const [data] = useLoad(`/api/customers?${new URLSearchParams({ search, stage, mine: String(mine) })}`);

  useEffect(() => {
    try { sessionStorage.setItem(KEY, JSON.stringify({ search, stage, mine })); } catch { /* private window */ }
  }, [search, stage, mine]);

  return (
    <>
      <div className="title-line">
        <h1>Clients{data ? ` (${data.total})` : ""}</h1>
        <button type="button" className="btn" onClick={() => setShowNew(!showNew)}>Nouveau client</button>
      </div>
      {showNew && <NewContactForm />}
      <input type="search" aria-label="Rechercher" placeholder="Rechercher : nom, téléphone, réf. STEG" value={search}
        onChange={(e) => setSearch(e.target.value)} style={{ marginBottom: ".75rem" }} />
      <div className="pair">
        <select aria-label="Étape" value={stage} onChange={(e) => setStage(e.target.value)}>
          <option value="all">Toutes les étapes</option>
          {opts?.stages.map((s) => <option key={s.key} value={s.key}>{s.label}</option>)}
        </select>
        <label className="switch"><input type="checkbox" role="switch" checked={mine} onChange={(e) => setMine(e.target.checked)} />
          Mes clients</label>
      </div>
      {data && !data.rows.length && <p className="caption">Aucun client ne correspond. Changez la recherche, ou créez un client.</p>}
      {data?.rows.map((r) => <CustomerRow key={r.id} row={r} />)}
    </>
  );
}
