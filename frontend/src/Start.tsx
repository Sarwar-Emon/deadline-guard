import { useEffect, useState } from "react";
import { api, type StartGuide, type StartStep } from "./api";
import { fmtDate } from "./format";

type PathId = "bachelor" | "master";

function tomorrowIso(): string {
  const t = new Date();
  t.setDate(t.getDate() + 1);
  return `${t.getFullYear()}-${String(t.getMonth() + 1).padStart(2, "0")}-${String(t.getDate()).padStart(2, "0")}`;
}

function Window({ s }: { s: StartStep }) {
  if (!s.start_by || !s.finish_by) return null;
  const label =
    s.status === "now" ? "Do this now"
    : s.status === "past" ? "Window passed. If you have not done it, do it now."
    : "Coming up";
  return (
    <p className={`window w-${s.status}`}>
      <strong>{fmtDate(s.start_by)} to {fmtDate(s.finish_by)}</strong>
      <span>{label}</span>
    </p>
  );
}

export default function Start() {
  const [path, setPath] = useState<PathId>("bachelor");
  const [term, setTerm] = useState("");
  const [data, setData] = useState<StartGuide | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    const q = new URLSearchParams({ path });
    if (term) q.set("term_start", term);
    api<StartGuide>(`/start-guide?${q.toString()}`, { auth: false })
      .then((d) => { setData(d); setError(""); })
      .catch((e) => setError(e instanceof Error ? e.message : "Could not load."));
  }, [path, term]);

  if (!data) return error ? <p className="error" role="alert">{error}</p> : <p className="muted">Loading...</p>;

  return (
    <div className="page">
      <h1>{data.title}</h1>
      <p className="lead">{data.intro}</p>
      <p className="notice" role="note">{data.disclaimer}</p>

      <fieldset className="picker">
        <legend>Which path are you on?</legend>
        {data.paths.map((p) => (
          <label key={p.id} className={`choice ${path === p.id ? "on" : ""}`}>
            <input type="radio" name="path" value={p.id} checked={path === p.id} onChange={() => setPath(p.id)} />
            <span><strong>{p.title}</strong><br /><span className="small muted">{p.summary}</span></span>
          </label>
        ))}
      </fieldset>

      <label className="termdate">
        When does your program start? (optional)
        <input type="date" min={tomorrowIso()} value={term} onChange={(e) => setTerm(e.target.value)} />
        <span className="small muted">Use the first day of classes, or your best guess. We never save this date.</span>
      </label>
      {error && <p className="error" role="alert">{error}</p>}
      {data.term_start && <p className="small muted">{data.date_note}</p>}
      <p className="small muted">Checked on {fmtDate(data.last_reviewed)}. Each step lists its sources.</p>

      <ol className="rail">
        {data.steps.map((s) => (
          <li key={s.id} className={s.status === "now" ? "here" : ""}>
            <details open={s.status === "now" || undefined}>
              <summary>
                <span className="step-title">{s.title}</span>
                {s.finish_by && <span className="step-len">Finish by {fmtDate(s.finish_by)}</span>}
                {s.status === "now" && <span className="you">Do this now</span>}
              </summary>
              <Window s={s} />
              {s.key_date && <p className="window w-key"><strong>{fmtDate(s.key_date.date)}</strong><span>{s.key_date.label}</span></p>}
              <p>{s.summary}</p>
              <h3>What you do</h3>
              <ul>{s.you_do.map((t) => <li key={t}>{t}</li>)}</ul>
              {s.path_notes.length > 0 && (
                <>
                  <h3>{path === "bachelor" ? "For a bachelor's" : "For a master's"}</h3>
                  <ul>{s.path_notes.map((t) => <li key={t}>{t}</li>)}</ul>
                </>
              )}
              <h3>Watch out</h3>
              <ul className="warn">{s.watch_out.map((t) => <li key={t}>{t}</li>)}</ul>
              <p className="small">
                Sources:{" "}
                {s.sources.map((src, i) => (
                  <span key={src.url}>{i > 0 && ", "}<a href={src.url} target="_blank" rel="noreferrer">{src.title}</a></span>
                ))}
              </p>
            </details>
          </li>
        ))}
      </ol>
    </div>
  );
}
