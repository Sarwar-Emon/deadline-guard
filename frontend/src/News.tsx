import { useCallback, useEffect, useState } from "react";
import { api, type NewsItem, type NewsList } from "./api";
import { fmtDate, fmtStamp, plural } from "./format";

const STATUS: Record<NewsItem["status"], string> = {
  proposed: "Proposed rule", final: "Final rule", notice: "Notice", order: "Presidential order",
};

export default function News({ loggedIn }: { loggedIn: boolean }) {
  const [data, setData] = useState<NewsList | null>(null);
  const [topic, setTopic] = useState("");
  const [status, setStatus] = useState("");
  const [mine, setMine] = useState(false);
  const [error, setError] = useState("");
  const [msg, setMsg] = useState("");
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    const q = new URLSearchParams();
    if (topic) q.set("topic", topic);
    if (status) q.set("status", status);
    if (mine && loggedIn) q.set("mine", "true");
    try {
      setData(await api<NewsList>(`/news?${q}`));
      setError("");
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not load the news.");
    }
  }, [topic, status, mine, loggedIn]);
  useEffect(() => { load(); }, [load]);

  async function refresh() {
    setBusy(true);
    setMsg("");
    try {
      const r = await api<{ new: number; updated: number; errors: number }>("/news/refresh", { method: "POST" });
      setMsg(r.errors > 0 && r.new === 0 && r.updated === 0
        ? "The Federal Register did not answer. Try again later."
        : `Done. ${r.new} new ${plural(r.new, "item")}, ${r.updated} updated.`);
      await load();
    } catch (e) {
      setMsg(e instanceof Error ? e.message : "Could not check for news.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="page">
      <h1>New rules and news</h1>
      <p className="lead">
        Proposed and final rules, notices and presidential orders about F-1, OPT, H-1B and green cards. They come straight
        from the Federal Register, the US government's daily journal. We do not rewrite them.
      </p>

      <div className="filters">
        <div className="chips" role="group" aria-label="Topic">
          <button className={topic === "" ? "chip on" : "chip"} onClick={() => setTopic("")}>All topics</button>
          {data && Object.entries(data.topics).map(([k, label]) => (
            <button key={k} className={topic === k ? "chip on" : "chip"} onClick={() => setTopic(topic === k ? "" : k)}>{label}</button>
          ))}
        </div>
        <label className="inline">Type
          <select value={status} onChange={(e) => setStatus(e.target.value)}>
            <option value="">All</option><option value="proposed">Proposed rules</option>
            <option value="final">Final rules</option><option value="notice">Notices</option>
            <option value="order">Presidential orders</option>
          </select>
        </label>
        {loggedIn && <label className="inline"><input type="checkbox" checked={mine} onChange={(e) => setMine(e.target.checked)} /> Only what affects my stage</label>}
        {loggedIn && <button className="button" onClick={refresh} disabled={busy}>{busy ? "Checking..." : "Check for new rules"}</button>}
      </div>
      {msg && <p className="notice" role="status">{msg}</p>}
      {error && <p className="error" role="alert">{error}</p>}

      {data && (
        <>
          <p className="small muted">
            {data.total} {plural(data.total, "item")}.{" "}
            {data.last_synced ? `Last updated ${fmtStamp(data.last_synced)}.` : "Not updated yet."} Source: {data.source}
          </p>
          {data.items.length === 0 ? (
            <p className="empty-note">
              Nothing here yet. The list fills when the daily update runs{loggedIn ? ", or click \"Check for new rules\"" : ""}.
            </p>
          ) : (
            <ul className="news">
              {data.items.map((n) => (
                <li key={n.document_number} className={`n-${n.status}`}>
                  <p className="news-meta">
                    <span className="status">{STATUS[n.status]}</span> {fmtDate(n.publication_date)}
                    {n.affects_you && <span className="affects">Affects your stage</span>}
                  </p>
                  <h2><a href={n.html_url} target="_blank" rel="noreferrer">{n.title}</a></h2>
                  {n.abstract && <p className="abstract">{n.abstract.length > 420 ? `${n.abstract.slice(0, 420)}...` : n.abstract}</p>}
                  <p className="news-facts">
                    {n.comment_open && n.comments_close_on && (
                      <span className="open">Public comments close {fmtDate(n.comments_close_on)}
                        {n.days_to_comment_close !== null && ` (${n.days_to_comment_close} ${plural(n.days_to_comment_close, "day")})`}</span>
                    )}
                    {!n.comment_open && n.comments_close_on && <span>Comments closed {fmtDate(n.comments_close_on)}</span>}
                    {n.effective_on && <span>Takes effect {fmtDate(n.effective_on)}</span>}
                    {n.topic_labels.length > 0 && <span>{n.topic_labels.join(", ")}</span>}
                  </p>
                </li>
              ))}
            </ul>
          )}
        </>
      )}
    </div>
  );
}
