import { useEffect, type ReactNode } from "react";
import { Link, NavLink, Outlet } from "react-router";

import { startWidget } from "../widget/boot";
import { Icon } from "./Icon";
import { PAGE, PAGES } from "./pages";

/** Open the chat widget with a question already sent. */
export function ask(text: string): void {
  window.driftChat?.ask(text);
}

export function AskButton({ text, className = "btn", children, label }: { text: string; className?: string; children: ReactNode; label?: string }) {
  return (
    <button className={className} type="button" onClick={() => ask(text)} aria-label={label} title={label}>
      {children}
    </button>
  );
}

/** Page heading with the owner's edit link. */
export function PageHead({ pageKey }: { pageKey: string }) {
  const page = PAGE[pageKey];
  useEffect(() => {
    document.title = `${page.title} · Drift Studio`;
  }, [page.title]);
  return (
    <div className="page-head">
      <h1>{page.title}</h1>
      <Link className="edit" to={page.editHref} title="Opens the owner screen (login required)">
        <Icon name="pencil" size={16} />
        Edit
      </Link>
    </div>
  );
}

export function LoadError({ message }: { message: string }) {
  return (
    <div className="panel empty" role="alert">
      <p>{message}</p>
    </div>
  );
}

export function SiteLayout() {
  // The chat bubble belongs to the public pages; owner screens hide it.
  useEffect(() => {
    const widget = startWidget("", window.location.origin);
    widget.host.hidden = false;
    return () => {
      widget.close();
      widget.host.hidden = true;
    };
  }, []);

  return (
    <>
      <a className="skip" href="#main">
        Skip to content
      </a>
      <header className="topbar">
        <Link className="brand" to="/" aria-label="Drift Studio home">
          <img src="/brand/drift-mark-light.png" alt="" width={40} height={31} />
        </Link>
        <nav className="nav" aria-label="Studio pages">
          <NavLink to="/" end>
            Home
          </NavLink>
          {PAGES.map((p) => (
            <NavLink key={p.key} to={p.href}>
              {p.title}
            </NavLink>
          ))}
        </nav>
        <Link className="login" to="/owner/classes">
          <Icon name="lock" size={16} />
          <span>Owner login</span>
        </Link>
      </header>

      <Outlet />

      <footer className="foot">Demo assistant for Drift Studio. Pages are view only. Nothing here is a real booking.</footer>
    </>
  );
}
