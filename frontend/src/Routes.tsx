import { useEffect, useRef, useState } from "react";
import { api, type RouteInfo, type RoutesGuide } from "./api";
import { fmtDate } from "./format";

function List({ title, items, warn }: { title: string; items: string[]; warn?: boolean }) {
  return (
    <>
      <h3>{title}</h3>
      <ul className={warn ? "warn" : undefined}>{items.map((t) => <li key={t}>{t}</li>)}</ul>
    </>
  );
}

function Detail({ r }: { r: RouteInfo }) {
  return (
    <>
      <p>{r.fits}</p>
      <p><strong>Who files:</strong> {r.who_files}</p>
      <List title="What you need" items={r.requirements} />
      <List title="Steps" items={r.steps} />
      <p><strong>How long:</strong> {r.timeline}</p>
      <List title="Watch out" items={r.risks} warn />
      <List title="Questions to ask a lawyer" items={r.ask_a_lawyer} />
      <p className="small">
        Sources:{" "}
        {r.sources.map((s, i) => (
          <span key={s.url}>{i > 0 && ", "}<a href={s.url} target="_blank" rel="noreferrer">{s.title}</a></span>
        ))}
        . Checked on {fmtDate(r.last_checked)}.
      </p>
    </>
  );
}

export default function Routes() {
  const [data, setData] = useState<RoutesGuide | null>(null);
  const [error, setError] = useState("");
  const [open, setOpen] = useState<string | null>(null);
  const refs = useRef<Record<string, HTMLDetailsElement | null>>({});

  useEffect(() => {
    api<RoutesGuide>("/routes", { auth: false }).then(setData).catch((e) => setError(e instanceof Error ? e.message : "Could not load."));
  }, []);

  function show(id: string) {
    setOpen(id);
    window.setTimeout(() => refs.current[id]?.scrollIntoView({ block: "start", behavior: "smooth" }), 0);
  }

  if (error) return <p className="error" role="alert">{error}</p>;
  if (!data) return <p className="muted">Loading...</p>;

  return (
    <div className="page wide">
      <h1>{data.title}</h1>
      <p className="lead">{data.intro}</p>
      <p className="notice" role="note">{data.disclaimer}</p>
      <p className="small muted">Checked on {fmtDate(data.last_reviewed)}. Every route lists its official sources.</p>

      <h2 className="sect">Compare side by side</h2>
      <div className="table-wrap" tabIndex={0} role="region" aria-label="Green card routes comparison table, scrolls sideways on small screens">
        <table className="compare">
          <thead>
            <tr>
              <th scope="col">Route</th>
              {data.compare_columns.map((c) => <th scope="col" key={c.key}>{c.label}</th>)}
            </tr>
          </thead>
          {data.groups.map((g) => (
            <tbody key={g.id}>
              <tr className="grp"><th colSpan={data.compare_columns.length + 1} scope="colgroup">{g.title}</th></tr>
              {data.routes.filter((r) => r.group === g.id).map((r) => (
                <tr key={r.id}>
                  <th scope="row"><button type="button" className="linklike" onClick={() => show(r.id)}>{r.name}</button></th>
                  {data.compare_columns.map((c) => <td key={c.key}>{r.compare[c.key]}</td>)}
                </tr>
              ))}
            </tbody>
          ))}
        </table>
      </div>
      <p className="small muted">Select a route name to read its details below.</p>

      <aside className="notice bulletin">
        <h3>{data.visa_bulletin.title}</h3>
        <p>{data.visa_bulletin.text} <a href={data.visa_bulletin.url} target="_blank" rel="noreferrer">Open the Visa Bulletin</a>.</p>
      </aside>

      {data.groups.map((g) => (
        <section className="group" key={g.id}>
          <h2>{g.title}</h2>
          <p className="small muted">{g.note}</p>
          <div className="route-list">
            {data.routes.filter((r) => r.group === g.id).map((r) => (
              <details
                key={r.id}
                ref={(el) => { refs.current[r.id] = el; }}
                open={open === r.id || undefined}
                onToggle={(e) => { if (!(e.currentTarget as HTMLDetailsElement).open && open === r.id) setOpen(null); }}
              >
                <summary>
                  <span className="step-title">{r.name}</span>
                  <span className="step-len">{r.short}</span>
                </summary>
                <Detail r={r} />
              </details>
            ))}
          </div>
        </section>
      ))}
    </div>
  );
}
