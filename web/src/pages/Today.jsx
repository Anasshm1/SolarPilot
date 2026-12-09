// CRM home, "Aujourd'hui": the day's work first. Clients and the dashboard are one tap away.
import { useState } from "react";
import { Link } from "react-router-dom";
import { useLoad, useTitle } from "../api.js";
import { Calendar, Chip, CustomerRow, DoneMenu, Kpis, Loading, NewContactForm, Section } from "../ui.jsx";

// One task: the name opens the file, the button does the task (call, follow-up, answer),
// "Fait" closes it and plans the next reminder.
function TaskRow({ task, onDone }) {
  const { action } = task;
  return (
    <div className="card card-row">
      <div className="grow">
        <Link className="name-link" to={`/clients/${task.id}`}>{task.name}</Link>
        <div className="sp-row-title"><Chip chip={task.stage} /> <Chip chip={task.temperature} /></div>
        <div className="sp-muted">{task.detail}</div>
      </div>
      <div className="row-actions">
        {action.href
          ? <a className="btn" href={action.href} target={action.href.startsWith("http") ? "_blank" : undefined} rel="noreferrer">{action.label}</a>
          : <Link className="btn" to={`/clients/${task.id}`}>{action.label}</Link>}
        {task.done && <DoneMenu customerId={task.id} kind={task.done} label="Fait" onDone={onDone} />}
      </div>
    </div>
  );
}

export default function Today() {
  useTitle("Aujourd'hui");
  const [data, reload] = useLoad("/api/today");
  const [showNew, setShowNew] = useState(false);
  if (!data) return <Loading />;
  return (
    <>
      <h1>Aujourd'hui</h1>
      <p className="caption">{data.caption} · <a href={data.site_url} target="_blank" rel="noreferrer">Voir mon site</a></p>
      <Kpis tiles={data.kpis} />
      <div className="pair">
        <Link className="btn primary" to="/devis">Nouveau devis</Link>
        <button type="button" className="btn" onClick={() => setShowNew(!showNew)}>Nouveau client</button>
      </div>
      {showNew && <NewContactForm />}

      <Section>À traiter ({data.tasks.length})</Section>
      {!data.tasks.length && <p className="caption">Rien à traiter aujourd'hui. Les nouveaux contacts et les rappels arrivent ici.</p>}
      {data.tasks.map((t) => <TaskRow key={t.id} task={t} onDone={reload} />)}

      <Section>Agenda</Section>
      <Calendar days={data.calendar} />
      {!data.coming.length && <p className="caption">Aucun rappel prévu ces deux semaines. Ajoutez-en avec « Fait » ou depuis une fiche client.</p>}
      {data.coming.map((day) => (
        <div key={day.title}>
          <p><b>{day.title}</b></p>
          {day.rows.map((r) => <CustomerRow key={r.id} row={r} />)}
        </div>
      ))}
    </>
  );
}
