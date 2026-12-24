import { useEffect, useState, type FormEvent } from "react";
import { Link, Navigate, useLocation } from "react-router";

import { ApiError, authApi } from "../api";
import "./owner.css";

/** /owner_login: not linked from the site. After logging in, back to the owner screen that was asked for. */
export function LoginPage() {
  const from = (useLocation().state as { from?: string } | null)?.from ?? "/owner";
  const [loggedIn, setLoggedIn] = useState(false);
  const [username, setUsername] = useState("admin");
  const [password, setPassword] = useState("");
  const [code, setCode] = useState("");
  const [askCode, setAskCode] = useState(false); // two-step login: the backend asks once the password is right
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    document.title = "Owner login · Drift Studio";
    authApi
      .me()
      .then(() => setLoggedIn(true))
      .catch((err: unknown) => {
        if (err instanceof ApiError && err.status === 404) setError("Owner login is switched off on this server (no owner account yet).");
        else if (err instanceof ApiError && err.status !== 401) setError(err.message);
      });
  }, []);

  async function submit(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await authApi.login(username, password, code);
      setLoggedIn(true);
    } catch (err) {
      setCode("");
      if (err instanceof ApiError && err.status === 428) {
        setAskCode(true);
        return;
      }
      setError(err instanceof ApiError ? err.message : "Something went wrong.");
      if (!askCode) setPassword("");
    } finally {
      setBusy(false);
    }
  }

  if (loggedIn) return <Navigate to={from} replace />;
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
        {askCode && (
          <div className="field">
            <label htmlFor="code">6-digit code from your authenticator app</label>
            <input id="code" inputMode="numeric" autoComplete="one-time-code" autoFocus maxLength={10} value={code} onChange={(e) => setCode(e.target.value)} required />
          </div>
        )}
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
