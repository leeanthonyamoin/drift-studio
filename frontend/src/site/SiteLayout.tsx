import { useEffect, useRef, useState, type ReactNode } from "react";
import { Link, NavLink, Outlet, useLocation, useNavigationType } from "react-router";

import { CHAT_ENABLED } from "../lib/chat";
import { useScrolled } from "../lib/useScrolled";
import { useScrollFade } from "../lib/useScrollFade";
import { startWidget } from "../widget/boot";
import { BackToOwner } from "./BackToOwner";
import { Icon } from "./Icon";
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

/** The hamburger menu on small screens. Closes on a new page, Escape, or a press or focus outside the header. */
function useMenu(pathname: string) {
  const [open, setOpen] = useState(false);
  const header = useRef<HTMLElement>(null);
  const button = useRef<HTMLButtonElement>(null);

  useEffect(() => setOpen(false), [pathname]);

  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key !== "Escape") return;
      setOpen(false);
      button.current?.focus();
    };
    const onOutside = (e: Event) => {
      if (!header.current?.contains(e.target as Node)) setOpen(false);
    };
    document.addEventListener("keydown", onKey);
    document.addEventListener("pointerdown", onOutside);
    document.addEventListener("focusin", onOutside);
    return () => {
      document.removeEventListener("keydown", onKey);
      document.removeEventListener("pointerdown", onOutside);
      document.removeEventListener("focusin", onOutside);
    };
  }, [open]);

  return { open, setOpen, header, button };
}

export function SiteLayout() {
  // Over the home page's photo the header starts clear and turns solid on scroll.
  // The other pages have a light background, where its white text needs the solid bar.
  const { pathname } = useLocation();
  const overHero = pathname === "/";
  const scrolled = useScrolled();
  const { open, setOpen, header, button } = useMenu(pathname);
  const headerClass = ["topbar", overHero && "over-hero", overHero && !scrolled && !open && "is-clear", open && "is-open"].filter(Boolean).join(" ");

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
      <header className={headerClass} ref={header}>
        <Link className="brand" to="/" aria-label="Drift Studio home">
          <img src="/brand/drift-wordmark-light.png" alt="" width={132} height={41} />
        </Link>
        <button
          className="menu-btn"
          type="button"
          ref={button}
          aria-label={open ? "Close menu" : "Open menu"}
          aria-expanded={open}
          aria-controls="site-menu"
          onClick={() => setOpen(!open)}
        >
          <Icon name={open ? "close" : "menu"} size={26} />
        </button>
        <nav className="nav" id="site-menu" aria-label="Studio pages">
          <NavLink to="/" end onClick={() => setOpen(false)}>
            Home
          </NavLink>
          {PAGES.map((p) => (
            <NavLink key={p.key} to={p.href} onClick={() => setOpen(false)}>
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
