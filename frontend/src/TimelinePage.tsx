import { type FormEvent, useCallback, useEffect, useState } from "react";
import { api, type Deadline, type Me, type Timeline, type Unemployment } from "./api";
import { fmtDate, inDays, monthDay, plural, todayIso } from "./format";

const KIND: Record<Deadline["kind"], string> = {
  deadline: "Deadline", opens: "Window opens", milestone: "Milestone", heads_up: "Heads-up",
};

function Gauge({ u }: { u: Unemployment }) {
  const filled = Math.min(u.used, u.limit);
  const over = u.used - u.limit;
  return (
    <section className={`gauge s-${u.status}`} aria-labelledby="gauge-h">
      <h2 id="gauge-h">Unemployment days</h2>
      <p className="gauge-count"><b>{u.used}</b> of {u.limit} days used</p>
      <div className="ticks" role="img" aria-label={`${u.used} of ${u.limit} unemployment days used`}>
        {Array.from({ length: u.limit }, (_, i) => <i key={i} className={i < filled ? "used" : ""} />)}
      </div>
      <p>
        {u.status === "over"
          ? `You are ${over} ${plural(over, "day")} over the limit. Talk to your school (DSO) today.`
          : `You have ${u.left} ${plural(u.left, "day")} left.`}
        {u.unemployed_today && u.limit_reached_on && ` If you do not start a job of 20 or more hours a week, you reach the limit on ${fmtDate(u.limit_reached_on)}.`}
      </p>
      <p className="small muted">{u.note}</p>
    </section>
  );
}

function Row({ d, onDone, onDelete }: { d: Deadline; onDone: (d: Deadline) => void; onDelete: (d: Deadline) => void }) {
  const { mon, day, year } = monthDay(d.due);
  return (
    <li className={`row u-${d.urgency}${d.done ? " is-done" : ""}`}>
      <div className="when" aria-label={fmtDate(d.due)}>
        <span className="mon">{mon}</span><span className="day">{day}</span><span className="yr">{year}</span>
      </div>
      <div className="what">
        <h3>{d.title}</h3>
        <p className="tag">{d.mine ? "Yours" : KIND[d.kind]}{d.approximate ? ", about" : ""}</p>
        {d.detail && <p className="detail">{d.detail}</p>}
        <p className="basis">
          {d.basis}
          {d.link && <> <a href={d.link} target="_blank" rel="noreferrer">Official source</a></>}
        </p>
        {d.mine && (
          <p className="row-actions">
            <label className="inline"><input type="checkbox" checked={Boolean(d.done)} onChange={() => onDone(d)} /> Done</label>
            <button type="button" className="link" onClick={() => onDelete(d)}>Delete</button>
          </p>
        )}
      </div>
      <div className="left" aria-label={inDays(d.days_left)}>
        {d.days_left < 0 ? <span className="num-small">passed</span> :
          d.days_left === 0 ? <span className="num-small">today</span> :
            <><span className="num">{d.days_left}</span><span className="unit">{plural(d.days_left, "day")}</span></>}
      </div>
    </li>
  );
}

function Group({ title, rows, ...rest }: { title: string; rows: Deadline[]; onDone: (d: Deadline) => void; onDelete: (d: Deadline) => void }) {
  if (!rows.length) return null;
  return (
    <section className="group">
      <h2>{title}</h2>
      <ul className="ledger">{rows.map((d) => <Row key={d.key} d={d} {...rest} />)}</ul>
    </section>
  );
}

export default function TimelinePage({ me }: { me: Me | null }) {
  const [data, setData] = useState<Timeline | null>(null);
  const [error, setError] = useState("");
  const [asOf, setAsOf] = useState("");
  const [title, setTitle] = useState("");
  const [due, setDue] = useState("");
  const [notes, setNotes] = useState("");
  const [saving, setSaving] = useState(false);

  const load = useCallback(async () => {
    try {
      setData(await api<Timeline>(`/timeline${asOf ? `?as_of=${asOf}` : ""}`));
      setError("");
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not load your dates.");
    }
  }, [asOf]);
  useEffect(() => { load(); }, [load]);

  async function addDeadline(e: FormEvent) {
    e.preventDefault();
    setSaving(true);
    try {
      await api("/deadlines", { method: "POST", body: { title, due_date: due, notes } });
      setTitle(""); setDue(""); setNotes("");
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save.");
    } finally {
      setSaving(false);
    }
  }
  async function toggleDone(d: Deadline) {
    if (!d.id) return;
    await api(`/deadlines/${d.id}`, { method: "PUT", body: { title: d.title, due_date: d.due, notes: d.detail, done: !d.done } }).catch(() => undefined);
    load();
  }
  async function remove(d: Deadline) {
    if (!d.id) return;
    await api(`/deadlines/${d.id}`, { method: "DELETE" }).catch(() => undefined);
    load();
  }

  if (error && !data) return <p className="error" role="alert">{error}</p>;
  if (!data) return <p className="muted">Loading your dates...</p>;

  const rows = data.deadlines;
  const generated = rows.filter((r) => !r.mine);
  const next = data.next;
  const urgent = rows.filter((r) => r.urgency === "urgent");
  const soon = rows.filter((r) => r.urgency === "soon");
  const later = rows.filter((r) => r.urgency === "later");
  const past = rows.filter((r) => r.urgency === "past");

  return (
    <div className="page">
      {next ? (
        <section className={`next u-${next.urgency}`} aria-labelledby="next-h">
          <h1 id="next-h" className="sr">Your next date</h1>
          <p className="next-count">
            {next.days_left === 0 ? <b>Today</b> : <><b>{next.days_left}</b> {plural(next.days_left, "day")}</>}
          </p>
          <div>
            <p className="next-what">{next.title}</p>
            <p className="next-date">{fmtDate(next.due)}</p>
            {next.detail && <p className="next-detail">{next.detail}</p>}
          </div>
        </section>
      ) : (
        <section className="next empty">
          <h1>Start with your dates</h1>
          <p className="lead">
            {generated.length === 0
              ? "Tell us where you are (student, OPT, STEM OPT, H-1B) and the dates on your documents. We build your deadlines from them."
              : "Nothing is coming up. Check Pathway to see what usually comes next."}
          </p>
          <a className="button primary" href="#/profile">{generated.length === 0 ? "Add my dates" : "Edit my dates"}</a>
        </section>
      )}

      {data.unemployment && <Gauge u={data.unemployment} />}

      {data.stage === "student" && !me?.profile.program_end_date && (
        <p className="notice">Add your program end date from your I-20 in <a href="#/profile">Profile</a> to see your OPT window.</p>
      )}

      <Group title="In the next 7 days" rows={urgent} onDone={toggleDone} onDelete={remove} />
      <Group title="In the next 30 days" rows={soon} onDone={toggleDone} onDelete={remove} />
      <Group title="Later" rows={later} onDone={toggleDone} onDelete={remove} />

      <section className="group">
        <h2>Add your own date</h2>
        <form className="inline-form" onSubmit={addDeadline}>
          <label>What<input required maxLength={120} value={title} onChange={(e) => setTitle(e.target.value)} placeholder="Travel signature on my I-20" /></label>
          <label>When<input type="date" required value={due} onChange={(e) => setDue(e.target.value)} /></label>
          <label className="grow">Note (optional)<input maxLength={500} value={notes} onChange={(e) => setNotes(e.target.value)} /></label>
          <button className="primary" disabled={saving}>Add</button>
        </form>
        {error && <p className="error" role="alert">{error}</p>}
      </section>

      {past.length > 0 && (
        <details className="past">
          <summary>Already passed ({past.length})</summary>
          <ul className="ledger">{past.map((d) => <Row key={d.key} d={d} onDone={toggleDone} onDelete={remove} />)}</ul>
        </details>
      )}

      <section className="group">
        <h2>Rule changes to watch</h2>
        <p className="small muted">
          Checked on {fmtDate(data.rules_as_of)}. If one of these takes effect, the dates above may change.
        </p>
        <ul className="watch">
          {data.heads_up.map((h) => (
            <li key={h.id}>
              <details>
                <summary><span className="w-title">{h.title}</span> <span className="w-status">{h.status}</span></summary>
                <p>{h.summary}</p>
                <p><b>Effect on your dates:</b> {h.effect_on_dates}</p>
                <p className="small muted">As of {fmtDate(h.as_of)}. {h.link && <a href={h.link} target="_blank" rel="noreferrer">Official document</a>}</p>
              </details>
            </li>
          ))}
        </ul>
      </section>

      <details className="past">
        <summary>Planning ahead? See your dates on another day</summary>
        <label className="inline-form">Pretend today is
          <input type="date" value={asOf} onChange={(e) => setAsOf(e.target.value)} />
          {asOf && <button type="button" className="link" onClick={() => setAsOf("")}>Back to today ({fmtDate(todayIso())})</button>}
        </label>
      </details>

      <p className="small muted">{data.disclaimer}</p>
    </div>
  );
}
