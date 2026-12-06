import { type FormEvent, useState } from "react";
import { api } from "./api";

export default function Auth({ onDone }: { onDone: (token: string) => void }) {
  const [mode, setMode] = useState<"login" | "register">("register");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      const r = await api<{ access_token: string }>(`/auth/${mode}`, { method: "POST", body: { email, password }, auth: false });
      onDone(r.access_token);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Something went wrong.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="auth">
      <section>
        <h1>Know your dates before they know you.</h1>
        <p className="lead">
          Missing an OPT or STEM OPT date can cost an international student their work permit. Put your dates in once.
          Deadline Guard counts the days, counts your unemployment days, and tells you when a new rule is proposed.
        </p>
        <ul className="plain">
          <li>Your next deadlines, with the rule behind each one</li>
          <li>OPT unemployment counter (90 days, or 150 with STEM OPT)</li>
          <li>New rules from the Federal Register, tagged by who they affect</li>
          <li>The road from F-1 to green card, step by step</li>
        </ul>
        <p className="muted small">You can read the <a href="#/pathway">pathway</a> and the <a href="#/news">news</a> without an account.</p>
      </section>

      <form onSubmit={submit} className="panel" aria-labelledby="auth-h">
        <h2 id="auth-h">{mode === "register" ? "Create an account" : "Log in"}</h2>
        <label>Email
          <input type="email" autoComplete="email" required value={email} onChange={(e) => setEmail(e.target.value)} />
        </label>
        <label>Password
          <input type="password" required minLength={8} maxLength={72}
            autoComplete={mode === "register" ? "new-password" : "current-password"}
            value={password} onChange={(e) => setPassword(e.target.value)} />
          {mode === "register" && <span className="hint">At least 8 characters.</span>}
        </label>
        {error && <p className="error" role="alert">{error}</p>}
        <button className="primary" disabled={busy}>{busy ? "Please wait..." : mode === "register" ? "Create account" : "Log in"}</button>
        <p className="small muted">
          {mode === "register" ? "Already have an account? " : "New here? "}
          <button type="button" className="link" onClick={() => { setMode(mode === "register" ? "login" : "register"); setError(""); }}>
            {mode === "register" ? "Log in" : "Create an account"}
          </button>
        </p>
      </form>
    </div>
  );
}
