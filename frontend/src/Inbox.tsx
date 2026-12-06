import { useCallback, useEffect, useState } from "react";
import { api, type Note } from "./api";
import { fmtStamp } from "./format";

export default function Inbox({ onChange }: { onChange: (unread: number) => void }) {
  const [items, setItems] = useState<Note[] | null>(null);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    try {
      const r = await api<{ items: Note[]; unread: number }>("/notifications");
      setItems(r.items);
      onChange(r.unread);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not load alerts.");
    }
  }, [onChange]);
  useEffect(() => { load(); }, [load]);

  async function read(n: Note) {
    if (!n.read) await api(`/notifications/${n.id}/read`, { method: "POST" }).catch(() => undefined);
    load();
  }
  async function readAll() {
    await api("/notifications/read-all", { method: "POST" }).catch(() => undefined);
    load();
  }

  if (error) return <p className="error" role="alert">{error}</p>;
  if (!items) return <p className="muted">Loading...</p>;

  return (
    <div className="page">
      <h1>Alerts</h1>
      <p className="lead">Reminders about your dates and new rules that touch your stage. A daily job creates them.</p>
      {items.length > 0 && <button className="button" onClick={readAll}>Mark all as read</button>}
      {items.length === 0 ? (
        <p className="empty-note">No alerts yet. You get one when a date is 30, 7 or 1 days away (you can change this in Profile).</p>
      ) : (
        <ul className="alerts">
          {items.map((n) => (
            <li key={n.id} className={n.read ? "read" : "unread"}>
              <p className="news-meta">{n.kind === "deadline" ? "Deadline" : n.kind === "comment" ? "Public comment" : "News"} {fmtStamp(n.created_at)}</p>
              <h2>{n.title}</h2>
              {n.body && <p>{n.body}</p>}
              <p className="row-actions">
                {n.link && <a href={n.link} target="_blank" rel="noreferrer">Open</a>}
                {!n.read && <button className="link" onClick={() => read(n)}>Mark as read</button>}
              </p>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
