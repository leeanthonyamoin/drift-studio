import { useEffect, type ReactNode } from "react";
import { Link, NavLink, Outlet, useLocation, useNavigationType } from "react-router";

import { CHAT_ENABLED } from "../lib/chat";
import { useScrolled } from "../lib/useScrolled";
import { useScrollFade } from "../lib/useScrollFade";
import { startWidget } from "../widget/boot";
import { BackToOwner } from "./BackToOwner";
import { PAGE, PAGES } from "./pages";
import { SiteFooter } from "./SiteFooter";

/** Open the chat widget with a question already sent. */
export function ask(text: string): void {
  window.driftChat?.ask(text);
}

/** A button that asks the chat; nothing when the chat is off. */
export function AskButton({ text, className = "btn", children, label }: { text: string; className?: string; children: ReactNode; label?: string }) {
  if (!CHAT_ENABLED) return null;
  return (
    <button className={className} type="button" onClick={() => ask(text)} aria-label={label} title={label}>
      {children}
    </button>
  );
}

/** Page heading; also sets the tab title. */
export function PageHead({ pageKey }: { pageKey: string }) {
  const page = PAGE[pageKey];
  useEffect(() => {
    document.title = `${page.title} · Drift Studio`;
  }, [page.title]);
  return (
    <div className="page-head">
      <h1>{page.title}</h1>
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
  // Over the home page's photo the header starts clear and turns solid on scroll.
  // The other pages have a light background, where its white text needs the solid bar.
  const { pathname } = useLocation();
  const overHero = pathname === "/";
  const scrolled = useScrolled();
  const headerClass = ["topbar", overHero && "over-hero", overHero && !scrolled && "is-clear"].filter(Boolean).join(" ");

  useScrollFade();

  // A link to another page starts at its top; Back and Forward keep their place.
  const byLink = useNavigationType() !== "POP";
  useEffect(() => {
    if (byLink) window.scrollTo(0, 0);
  }, [pathname, byLink]);

  // The chat bubble belongs to the public pages; owner screens hide it.
  useEffect(() => {
    if (!CHAT_ENABLED) return;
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
      <aside className="closed-banner" aria-label="Studio notice">
        <p>
          <strong>Drift Studio is now closed.</strong> This website is for portfolio purposes only.
        </p>
      </aside>
      <header className={headerClass}>
        <Link className="brand" to="/" aria-label="Drift Studio home">
          <img src="/brand/drift-wordmark-light.png" alt="" width={132} height={41} />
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
      </header>

      <Outlet />

      <SiteFooter />
      <BackToOwner />
    </>
  );
}
