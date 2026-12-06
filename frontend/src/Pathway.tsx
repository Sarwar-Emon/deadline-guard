import { useEffect, useState } from "react";
import { api, type Pathway as PathwayData, type Stage } from "./api";
import { fmtDate } from "./format";

export default function Pathway({ stage }: { stage?: Stage }) {
  const [data, setData] = useState<PathwayData | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    api<PathwayData>("/pathway", { auth: false }).then(setData).catch((e) => setError(e instanceof Error ? e.message : "Could not load."));
  }, []);

  if (error) return <p className="error" role="alert">{error}</p>;
  if (!data) return <p className="muted">Loading...</p>;

  return (
    <div className="page">
      <h1>{data.title}</h1>
      <p className="lead">{data.intro}</p>
      <p className="small muted">Checked on {fmtDate(data.last_reviewed)}. Each step lists its sources.</p>

      <ol className="rail">
        {data.steps.map((s) => {
          const here = s.stage === stage;
          return (
            <li key={s.id} className={here ? "here" : ""}>
              <details open={here || undefined}>
                <summary>
                  <span className="step-title">{s.title}</span>
                  <span className="step-len">{s.length}</span>
                  {here && <span className="you">You are here</span>}
                </summary>
                <p>{s.summary}</p>
                <h3>What you do</h3>
                <ul>{s.you_do.map((t) => <li key={t}>{t}</li>)}</ul>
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
          );
        })}
      </ol>

      <section className="group">
        <h2>{data.other_options.title}</h2>
        <ul>{data.other_options.items.map((t) => <li key={t}>{t}</li>)}</ul>
        <p className="small muted">{data.other_options.note}</p>
      </section>
    </div>
  );
}
