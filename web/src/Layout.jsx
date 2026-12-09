// The CRM shell: the login card until a session exists, then the navigation (sidebar on a PC,
// bar at the bottom on a phone, as in the first version) around the current screen.
import { useCallback, useEffect, useState } from "react";
import { NavLink, Outlet } from "react-router-dom";
import { api } from "./api.js";
import Login from "./pages/Login.jsx";

export default function Layout() {
  const [session, setSession] = useState(null);
  const load = useCallback(() => api.get("/api/session").then(setSession).catch(() => setSession(null)), []);
  useEffect(() => {
    load();
    window.addEventListener("sp:logout", load);
    return () => window.removeEventListener("sp:logout", load);
  }, [load]);

  if (!session) return null;
  if (!session.member) return <Login session={session} onDone={load} />;

  const owner = session.member.is_owner;
  const places = [
    ["/", "Aujourd'hui", "Aujourd'hui", "today"],
    ["/clients", "Clients", "Clients", "groups"],
    ["/tableau", "Tableau de bord", "Tableau", "bar_chart"],
    ["/reglages", owner ? "Réglages" : "Mon compte", owner ? "Réglages" : "Compte", "settings"],
  ];
  const link = (to, label, icon) => (
    <NavLink key={to} to={to} end={to === "/"} className={({ isActive }) => `nav-link${isActive ? " on" : ""}`}>
      <span className="material-symbols-rounded" aria-hidden="true">{icon}</span>{label}
    </NavLink>
  );
  return (
    <div className="shell">
      <aside className="side">
        <div className="sp-brand">{session.company_name}</div>
        <div className="sp-muted">{session.member.name}</div>
        <nav aria-label="Navigation">{places.map(([to, label, , icon]) => link(to, label, icon))}</nav>
      </aside>
      <main className="main"><Outlet context={{ session, reload: load }} /></main>
      <nav className="bottom" aria-label="Navigation">{places.map(([to, , short, icon]) => link(to, short, icon))}</nav>
    </div>
  );
}
