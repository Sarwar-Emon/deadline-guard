import { type FormEvent, useCallback, useEffect, useState } from "react";
import { api, type Employment, type Me, type Profile, type Stage } from "./api";
import { fmtDate } from "./format";

type DateKey = "program_end_date" | "opt_recommendation_date" | "opt_start_date" | "opt_end_date" |
  "stem_start_date" | "stem_end_date" | "status_end_date" | "passport_expiry";

const STAGES: { value: Stage; label: string }[] = [
  { value: "student", label: "I am a student (F-1) and plan to apply for OPT" },
  { value: "post_opt", label: "I am on OPT (the first 12 months)" },
  { value: "stem_opt", label: "I am on the 24-month STEM OPT extension" },
  { value: "h1b", label: "I have an H-1B or another work visa" },
  { value: "green_card", label: "I am in the green card process" },
];

const FIELDS: { key: DateKey; label: string; hint?: string; stages: Stage[] }[] = [
  { key: "program_end_date", label: "Program end date", hint: "Printed on your I-20. It should match your real last day of studies.", stages: ["student"] },
  { key: "opt_recommendation_date", label: "Date your school recommended OPT (if it did)", hint: "You must file within 30 days of this date.", stages: ["student"] },
  { key: "opt_start_date", label: "OPT start date", hint: "On your EAD card. The unemployment counter starts here.", stages: ["post_opt", "stem_opt"] },
  { key: "opt_end_date", label: "OPT end date", hint: "On your EAD card.", stages: ["post_opt", "stem_opt"] },
  { key: "stem_start_date", label: "STEM OPT start date", hint: "On your new EAD card.", stages: ["stem_opt"] },
  { key: "stem_end_date", label: "STEM OPT end date (optional)", hint: "Leave empty and we use 24 months.", stages: ["stem_opt"] },
  { key: "status_end_date", label: "Your status or work permit ends", hint: "From your approval notice (I-797) or work permit.", stages: ["h1b", "green_card"] },
  { key: "passport_expiry", label: "Passport expiry date", stages: ["student", "post_opt", "stem_opt", "h1b", "green_card"] },
];
const REMINDER_CHOICES = [60, 30, 14, 7, 3, 1];

function EmploymentBox() {
  const [rows, setRows] = useState<Employment[]>([]);
  const [employer, setEmployer] = useState("");
  const [start, setStart] = useState("");
  const [end, setEnd] = useState("");
  const [hours, setHours] = useState(40);
  const [error, setError] = useState("");

  const load = useCallback(() => { api<Employment[]>("/employment").then(setRows).catch(() => undefined); }, []);
  useEffect(() => { load(); }, [load]);

  async function add(e: FormEvent) {
    e.preventDefault();
    try {
      await api("/employment", { method: "POST", body: { employer, start_date: start, end_date: end || null, hours_per_week: hours } });
      setEmployer(""); setStart(""); setEnd(""); setHours(40); setError("");
      load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save.");
    }
  }
  async function remove(id: number) {
    await api(`/employment/${id}`, { method: "DELETE" }).catch(() => undefined);
    load();
  }

  return (
    <section className="panel">
      <h2>My jobs on OPT</h2>
      <p className="small muted">These fill the unemployment counter. Days without a job of 20 or more hours a week count as unemployed.</p>
      {rows.length > 0 && (
        <ul className="plain-list">
          {rows.map((r) => (
            <li key={r.id}>
              <span><b>{r.employer}</b>, {fmtDate(r.start_date)} to {r.end_date ? fmtDate(r.end_date) : "now"}, {r.hours_per_week} hours a week</span>
              <button type="button" className="link" onClick={() => remove(r.id)}>Remove</button>
            </li>
          ))}
        </ul>
      )}
      <form className="inline-form" onSubmit={add}>
        <label>Employer<input required maxLength={100} value={employer} onChange={(e) => setEmployer(e.target.value)} /></label>
        <label>Start<input type="date" required value={start} onChange={(e) => setStart(e.target.value)} /></label>
        <label>End (empty = still working)<input type="date" value={end} onChange={(e) => setEnd(e.target.value)} /></label>
        <label>Hours a week<input type="number" min={1} max={80} value={hours} onChange={(e) => setHours(Number(e.target.value))} /></label>
        <button className="button">Add job</button>
      </form>
      {error && <p className="error" role="alert">{error}</p>}
    </section>
  );
}

export default function ProfilePage({ me, onSaved, onLogout }: { me: Me; onSaved: (m: Me) => void; onLogout: () => void }) {
  const [p, setP] = useState<Profile>(me.profile);
  const [msg, setMsg] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [confirm, setConfirm] = useState("");

  const set = <K extends keyof Profile>(k: K, v: Profile[K]) => setP((old) => ({ ...old, [k]: v }));

  async function save(e: FormEvent) {
    e.preventDefault();
    setBusy(true); setMsg(""); setError("");
    try {
      const saved = await api<Profile>("/profile", { method: "PUT", body: p });
      setP(saved);
      onSaved({ ...me, profile: saved });
      setMsg("Saved. Your dates are updated.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save.");
    } finally {
      setBusy(false);
    }
  }
  async function exportData() {
    const data = await api<unknown>("/me/export");
    const url = URL.createObjectURL(new Blob([JSON.stringify(data, null, 2)], { type: "application/json" }));
    const a = document.createElement("a");
    a.href = url; a.download = "deadline-guard-my-data.json"; a.click();
    URL.revokeObjectURL(url);
  }
  async function deleteAccount() {
    try {
      await api("/me", { method: "DELETE" });
      onLogout();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not delete.");
    }
  }

  const toggleDay = (n: number) => {
    const has = p.reminder_days.includes(n);
    set("reminder_days", (has ? p.reminder_days.filter((d) => d !== n) : [...p.reminder_days, n]).sort((a, b) => b - a));
  };

  return (
    <div className="page">
      <h1>My dates</h1>
      <p className="lead">Type the dates from your I-20, EAD card or approval notice. We only keep dates.</p>

      <form onSubmit={save} className="panel">
        <label>Where are you now?
          <select value={p.stage} onChange={(e) => set("stage", e.target.value as Stage)}>
            {STAGES.map((s) => <option key={s.value} value={s.value}>{s.label}</option>)}
          </select>
        </label>

        {(p.stage === "student" || p.stage === "post_opt") && (
          <label className="check"><input type="checkbox" checked={p.is_stem} onChange={(e) => set("is_stem", e.target.checked)} />
            My degree is on the STEM list (I may apply for the 24-month extension)</label>
        )}

        {FIELDS.filter((f) => f.stages.includes(p.stage)).map((f) => (
          <label key={f.key}>{f.label}
            <input type="date" value={p[f.key] ?? ""} onChange={(e) => set(f.key, e.target.value || null)} />
            {f.hint && <span className="hint">{f.hint}</span>}
          </label>
        ))}

        <fieldset>
          <legend>Remind me this many days before a date</legend>
          <div className="chips">
            {REMINDER_CHOICES.map((n) => (
              <label key={n} className={p.reminder_days.includes(n) ? "chip on" : "chip"}>
                <input type="checkbox" className="sr" checked={p.reminder_days.includes(n)} onChange={() => toggleDay(n)} />{n}
              </label>
            ))}
          </div>
        </fieldset>
        <label className="check"><input type="checkbox" checked={p.email_reminders} onChange={(e) => set("email_reminders", e.target.checked)} />
          Also send reminders to {me.email} (needs email set up on the server)</label>

        {error && <p className="error" role="alert">{error}</p>}
        {msg && <p className="notice" role="status">{msg} <a href="#/timeline">See my dates</a></p>}
        <button className="primary" disabled={busy}>{busy ? "Saving..." : "Save"}</button>
      </form>

      {(p.stage === "post_opt" || p.stage === "stem_opt") && <EmploymentBox />}

      <section className="panel">
        <h2>Your data</h2>
        <p className="small muted">Signed in as {me.email}. We store dates and the jobs you add. Nothing else.</p>
        <p className="row-actions">
          <button className="button" onClick={exportData}>Download my data</button>
          <button className="button" onClick={onLogout}>Log out</button>
        </p>
        <details>
          <summary>Delete my account</summary>
          <p>This deletes your account, dates, jobs and alerts for good. Type <b>delete</b> to confirm.</p>
          <div className="inline-form">
            <input aria-label="Type delete to confirm" value={confirm} onChange={(e) => setConfirm(e.target.value)} />
            <button className="button danger" disabled={confirm.trim().toLowerCase() !== "delete"} onClick={deleteAccount}>Delete everything</button>
          </div>
        </details>
      </section>
    </div>
  );
}
