import { createContext, useCallback, useContext, useEffect, useState } from "react";
import { Link, NavLink, Outlet, useLocation } from "react-router";

import { ApiError, authApi, type Owner } from "../api";
import { LoginPage } from "./LoginPage";
import "./owner.css";

type Flash = { kind: "ok" | "error"; text: string } | null;

type OwnerContext = {
  owner: Owner;
  flash: (kind: "ok" | "error", text: string) => void;
  /** Run an owner action: show `ok` when it works, the server's message when it doesn't. */
  run: (action: () => Promise<unknown>, ok: string) => Promise<boolean>;
};

const Ctx = createContext<OwnerContext | null>(null);

export function useOwner(): OwnerContext {
  const ctx = useContext(Ctx);
  if (!ctx) throw new Error("useOwner outside OwnerLayout");
  return ctx;
}

const NAV = [
  ["/owner", "Leads & chats"],
  ["/owner/classes", "Classes"],
  ["/owner/bookings", "Bookings"],
  ["/owner/studio", "Studio"],
  ["/owner/faqs", "FAQs"],
  ["/owner/announcements", "Announcements"],
  ["/owner/data", "Data health"],
  ["/owner/embed", "Embed"],
] as const;

/** Every /owner screen: checks the session, shows the login form when there is none. */
export function OwnerLayout() {
  const [owner, setOwner] = useState<Owner | null | undefined>(undefined); // undefined = still checking
  const [notice, setNotice] = useState<Flash>(null);
  const [offline, setOffline] = useState<string | null>(null);
  const { pathname } = useLocation();

  useEffect(() => {
    authApi
      .me()
      .then(setOwner)
      .catch((err: unknown) => {
        if (err instanceof ApiError && err.status === 404) setOffline("Owner login is switched off on this server (no ADMIN_PASSWORD).");
        else if (err instanceof ApiError && err.status !== 401) setOffline(err.message);
        setOwner(null);
      });
  }, []);

  useEffect(() => setNotice(null), [pathname]);

  const flash = useCallback((kind: "ok" | "error", text: string) => setNotice({ kind, text }), []);

  const run = useCallback(
    async (action: () => Promise<unknown>, ok: string) => {
      try {
        await action();
        setNotice({ kind: "ok", text: ok });
        return true;
      } catch (err) {
        if (err instanceof ApiError && err.status === 401) setOwner(null); // session ended
        setNotice({ kind: "error", text: err instanceof ApiError ? err.message : "Something went wrong." });
        return false;
      }
    },
    [],
  );

  useEffect(() => {
    document.title = "Owner · Drift Studio";
  }, []);

  if (owner === undefined) return <div className="owner-app" aria-busy="true" />;
  if (owner === null) return <LoginPage onLogin={setOwner} problem={offline} />;

  async function logout() {
    await authApi.logout().catch(() => undefined);
    setOwner(null);
  }

  return (
    <Ctx.Provider value={{ owner, flash, run }}>
      <div className="owner-app">
        <header className="o-top">
          <span className="o-brand">
            <Link to="/">
              <img src="/brand/drift-wordmark.png" alt="Drift Studio" width={96} height={30} />
            </Link>
            Owner
          </span>
          <nav aria-label="Owner screens">
            {NAV.map(([to, label]) => (
              <NavLink key={to} to={to} end={to === "/owner"}>
                {label}
              </NavLink>
            ))}
            <Link to="/">Site</Link>
            <button type="button" className="linkish" onClick={logout}>
              Log out
            </button>
          </nav>
        </header>
        <main className="o-main">
          {notice && (
            <div className={`flash ${notice.kind}`} role={notice.kind === "error" ? "alert" : "status"}>
              <span>{notice.text}</span>
              <button type="button" aria-label="Dismiss" onClick={() => setNotice(null)}>
                ×
              </button>
            </div>
          )}
          <Outlet />
        </main>
      </div>
    </Ctx.Provider>
  );
}
