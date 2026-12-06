import { useCallback, useEffect, useState } from "react";
import { api, getToken, setToken, setUnauthorizedHandler, type Me } from "./api";
import Auth from "./Auth";
import Inbox from "./Inbox";
import News from "./News";
import Pathway from "./Pathway";
import ProfilePage from "./ProfilePage";
import Routes from "./Routes";
import Start from "./Start";
import TimelinePage from "./TimelinePage";

type Route = "timeline" | "start" | "pathway" | "routes" | "news" | "profile" | "inbox";
const ROUTES: Route[] = ["timeline", "start", "pathway", "routes", "news", "profile", "inbox"];
const NEEDS_LOGIN: Route[] = ["timeline", "profile", "inbox"];
const LABELS: Record<Route, string> = {
  timeline: "My dates", start: "Start from zero", pathway: "Pathway", routes: "Green card routes", news: "News", profile: "Profile", inbox: "Alerts",
};

function routeFromHash(): Route {
  const h = window.location.hash.replace(/^#\/?/, "");
  return (ROUTES.includes(h as Route) ? h : "timeline") as Route;
}
export function go(route: Route): void {
  window.location.hash = `/${route}`;
}

export default function App() {
  const [token, setTok] = useState<string | null>(getToken());
  const [me, setMe] = useState<Me | null>(null);
  const [route, setRoute] = useState<Route>(routeFromHash());
  const [unread, setUnread] = useState(0);

  const logout = useCallback(() => { setToken(null); setTok(null); setMe(null); setUnread(0); }, []);

  useEffect(() => { setUnauthorizedHandler(logout); return () => setUnauthorizedHandler(null); }, [logout]);
  useEffect(() => {
    const on = () => setRoute(routeFromHash());
    window.addEventListener("hashchange", on);
    return () => window.removeEventListener("hashchange", on);
  }, []);
  useEffect(() => {
    if (!token) { setMe(null); return; }
    let alive = true;
    api<Me>("/me").then((m) => { if (alive) setMe(m); }).catch(() => undefined);
    return () => { alive = false; };
  }, [token]);
  useEffect(() => {
    if (!me) return;
    api<{ unread: number }>("/notifications").then((r) => setUnread(r.unread)).catch(() => undefined);
  }, [me, route]);

  const loggedIn = Boolean(token);
  const needsLogin = NEEDS_LOGIN.includes(route) && !loggedIn;

  return (
    <>
      <a className="skip" href="#main">Skip to content</a>
      <header className="top">
        <div className="top-in">
          <a className="brand" href="#/timeline" aria-label="Deadline Guard, home">
            <span className="mark" aria-hidden="true"><i /><i /><i /><i className="last" /></span>
            Deadline Guard
          </a>
          <nav aria-label="Main">
            {ROUTES.filter((r) => loggedIn || !NEEDS_LOGIN.includes(r) || r === "timeline").map((r) => (
              <a key={r} href={`#/${r}`} className={r === route ? "on" : ""} aria-current={r === route ? "page" : undefined}>
                {r === "timeline" && !loggedIn ? "Log in" : LABELS[r]}
                {r === "inbox" && unread > 0 && <span className="badge" aria-label={`${unread} unread`}>{unread}</span>}
              </a>
            ))}
          </nav>
        </div>
      </header>

      <main id="main">
        {needsLogin ? (
          <Auth onDone={(t) => { setToken(t); setTok(t); go("timeline"); }} />
        ) : route === "timeline" ? (
          <TimelinePage me={me} />
        ) : route === "start" ? (
          <Start />
        ) : route === "pathway" ? (
          <Pathway stage={me?.profile.stage} />
        ) : route === "routes" ? (
          <Routes />
        ) : route === "news" ? (
          <News loggedIn={loggedIn} />
        ) : route === "profile" ? (
          me ? <ProfilePage me={me} onSaved={setMe} onLogout={logout} /> : <p className="muted">Loading...</p>
        ) : (
          <Inbox onChange={setUnread} />
        )}
      </main>

      <footer className="foot">
        <p>
          Deadline Guard is a date calculator and news reader. It is not legal advice. Rules change, so check your
          dates with your school's international office (DSO) or an immigration lawyer.
        </p>
        <p>We keep only the dates you type. No passport, SEVIS or A-number. You can export or delete everything in Profile.</p>
      </footer>
    </>
  );
}
