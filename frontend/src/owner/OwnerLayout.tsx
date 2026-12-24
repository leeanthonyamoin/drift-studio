import { createContext, useCallback, useContext, useEffect, useState } from "react";
import { Link, Navigate, NavLink, Outlet, useLocation } from "react-router";

import { ApiError, authApi, type Owner } from "../api";
import { CHAT_ENABLED } from "../lib/chat";
import { ownerReturn } from "../lib/ownerReturn";
import "./owner.css";

type Flash = { kind: "ok" | "error"; text: string } | null;

type OwnerContext = {
  owner: Owner;
  flash: (kind: "ok" | "error", text: string) => void;
  /** Run an owner action: show `ok` when it works, the server's message when it doesn't. */
  run: (action: () => Promise<unknown>, ok: string) => Promise<boolean>;
  /** The same for a pop-up form: returns the problem for the form to show, or null when it worked. */
  save: (action: () => Promise<unknown>, ok: string) => Promise<string | null>;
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
  ["/owner/coaches", "Coaches"],
  ["/owner/bookings", "Bookings"],
  ["/owner/studio", "Studio"],
  ["/owner/faqs", "FAQs"],
  ["/owner/announcements", "Announcements"],
  ["/owner/data", "Data health"],
  ["/owner/embed", "Embed"],
] as const;

/** Every /owner screen: checks the session and goes to /owner_login when there is none. */
export function OwnerLayout() {
  const [owner, setOwner] = useState<Owner | null | undefined>(undefined); // undefined = still checking
  const [notice, setNotice] = useState<Flash>(null);
  const { pathname } = useLocation();

  useEffect(() => {
    authApi
      .me()
      .then(setOwner)
      .catch(() => setOwner(null)); // the login page says why, if it isn't just "not logged in"
  }, []);

  useEffect(() => setNotice(null), [pathname]);

  // Lets the site show "Back to owner", leading to this screen.
  useEffect(() => {
    if (owner) ownerReturn.set(pathname);
    else if (owner === null) ownerReturn.clear();
  }, [owner, pathname]);

  const flash = useCallback((kind: "ok" | "error", text: string) => setNotice({ kind, text }), []);

  const save = useCallback(async (action: () => Promise<unknown>, ok: string) => {
    try {
      await action();
      setNotice({ kind: "ok", text: ok });
      return null;
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) setOwner(null); // session ended
      return err instanceof ApiError ? err.message : "Something went wrong.";
    }
  }, []);

  const run = useCallback(
    async (action: () => Promise<unknown>, ok: string) => {
      const problem = await save(action, ok);
      if (problem) setNotice({ kind: "error", text: problem });
      return !problem;
    },
    [save],
  );

  useEffect(() => {
    document.title = "Owner · Drift Studio";
  }, []);

  if (owner === undefined) return <div className="owner-app" aria-busy="true" />;
  if (owner === null) return <Navigate to="/owner_login" replace state={{ from: pathname }} />;

  async function logout() {
    await authApi.logout().catch(() => undefined);
    setOwner(null);
  }

  return (
    <Ctx.Provider value={{ owner, flash, run, save }}>
      <div className="owner-app">
        <header className="o-top">
          <span className="o-brand">
            <Link to="/">
              <img src="/brand/drift-wordmark.png" alt="Drift Studio" width={96} height={30} />
            </Link>
            Owner
          </span>
          <nav aria-label="Owner screens">
            {NAV.filter(([to]) => CHAT_ENABLED || to !== "/owner/embed").map(([to, label]) => (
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
