import { useState, type FormEvent } from "react";
import { Link } from "react-router";

import { ApiError, authApi, type Owner } from "../api";

export function LoginPage({ onLogin, problem }: { onLogin: (owner: Owner) => void; problem?: string | null }) {
  const [username, setUsername] = useState("admin");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(problem ?? null);
  const [busy, setBusy] = useState(false);

  async function submit(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      onLogin(await authApi.login(username, password));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Something went wrong.");
      setPassword("");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="owner-app is-login">
      <form className="login-card" onSubmit={submit} aria-labelledby="login-title">
        <img src="/brand/drift-wordmark.png" alt="Drift Studio" width={115} height={36} />
        <h1 id="login-title">Owner login</h1>
        <p className="muted">Update classes, bookings, studio details and FAQs.</p>
        {error && (
          <div className="flash error" role="alert">
            <span>{error}</span>
          </div>
        )}
        <div className="field">
          <label htmlFor="username">Username</label>
          <input id="username" autoComplete="username" value={username} onChange={(e) => setUsername(e.target.value)} required />
        </div>
        <div className="field">
          <label htmlFor="password">Password</label>
          <input id="password" type="password" autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} required />
        </div>
        <button className="primary" disabled={busy}>
          {busy ? "Logging in…" : "Log in"}
        </button>
        <p className="muted" style={{ marginTop: 12 }}>
          <Link to="/">Back to the site</Link>
        </p>
      </form>
    </div>
  );
}
