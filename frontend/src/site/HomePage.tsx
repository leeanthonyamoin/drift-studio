import { useEffect } from "react";
import { Link, useLocation } from "react-router";

import { publicApi } from "../api";
import { scrollToSection } from "../lib/scroll";
import { useLoad } from "../lib/useLoad";
import { useReveal } from "../lib/useReveal";
import { Icon, type IconName } from "./Icon";

/** The two round buttons in the hero. Contact and FAQs stay in the top bar and the footer. */
const HERO_LINKS: { href: string; label: string; icon: IconName }[] = [
  { href: "/classes", label: "Classes", icon: "calendar" },
  { href: "/rental", label: "Rental", icon: "store" },
];

export function HomePage() {
  const { data, error } = useLoad(publicApi.home);
  const { hash, key } = useLocation();
  const loaded = !!(data || error);
  const statement = useReveal<HTMLElement>();
  const about = useReveal<HTMLElement>();
  const studio = useReveal<HTMLElement>();
  useEffect(() => {
    document.title = "Drift Studio";
  }, []);
  // "/#about": wait for the text above the section, then glide to it. `key` makes a second click work too.
  useEffect(() => {
    if (hash && loaded) scrollToSection(hash.slice(1));
  }, [hash, key, loaded]);

  return (
    <main id="main" className="home">
      {/* 1. Hero: the hall, the wordmark and two round buttons. Nothing else. */}
      <section className="hero" aria-labelledby="hero-title">
        <img
          className="hero-photo"
          src="/photos/studio-bright-1600.jpg"
          srcSet="/photos/studio-bright-900.jpg 900w, /photos/studio-bright-1600.jpg 1600w"
          sizes="100vw"
          width={1600}
          height={1200}
          alt=""
          fetchPriority="high"
        />
        <div className="hero-inner">
          <h1 id="hero-title" className="hero-logo">
            <img src="/brand/drift-wordmark-light.png" alt="Drift Studio" width={960} height={299} />
          </h1>
          <nav className="hero-links" aria-label="Start here">
            {HERO_LINKS.map((l) => (
              <Link key={l.href} className="orb" to={l.href}>
                <Icon name={l.icon} size={22} />
                <span>{l.label}</span>
              </Link>
            ))}
          </nav>
        </div>
        <a
          className="hero-scroll"
          href="#statement"
          aria-label="Scroll down"
          onClick={(e) => {
            e.preventDefault();
            scrollToSection("statement");
          }}
        >
          <span />
        </a>
      </section>

      {!!data?.announcements.length && (
        <div className="notices" role="status">
          {data.announcements.map((a) => (
            <p className="notice" key={a.id}>
              <Icon name="bell" size={18} />
              <span>
                <strong>Notice</strong> {a.message}
              </span>
            </p>
          ))}
        </div>
      )}

      {/* 2. What Drift is: the tagline and the offerings, revealed as you scroll. */}
      <section id="statement" className="statement" ref={statement} aria-label="What we do">
        <div className="statement-inner">
          {data?.tagline && <p className="statement-line reveal">{data.tagline}</p>}
          {!!data?.offerings.length && (
            <ol className="offer-list" role="list" aria-label="What the studio offers">
              {data.offerings.map((o, i) => (
                <li key={o} className="reveal" style={{ transitionDelay: `${0.12 + i * 0.08}s` }}>
                  <span className="offer-num">{String(i + 1).padStart(2, "0")}</span>
                  <span className="offer-name">{o}</span>
                </li>
              ))}
            </ol>
          )}
        </div>
      </section>

      {/* 3. About: the studio in its own words (Studio > About the studio > Description). */}
      <section id="about" className="about" ref={about} aria-labelledby="about-title">
        <div className="about-copy reveal">
          <p className="studio-eyebrow">About</p>
          <h2 id="about-title">About Drift Studio</h2>
          {data?.description && <p className="about-text">{data.description}</p>}
          <Link className="studio-link" to="/classes">
            See this week's classes <Icon name="arrow" size={18} />
          </Link>
        </div>
        <figure className="studio-frame reveal" style={{ transitionDelay: ".12s" }}>
          <img src="/photos/gallery/sign-and-speakers.jpg" width={800} height={600} loading="lazy" alt="The lit Drift Studio sign with the speakers beside the mirror wall." />
        </figure>
      </section>

      {/* 4. The room itself. */}
      <section className="studio-shot" ref={studio} aria-labelledby="studio-title">
        <figure className="studio-frame reveal">
          <img src="/photos/gallery/hall-evening.jpg" width={800} height={600} loading="lazy" alt="The Drift Studio dance hall in the evening, with dimmed lights and spotlights on the sign." />
        </figure>
        <div className="studio-copy reveal" style={{ transitionDelay: ".12s" }}>
          <p className="studio-eyebrow">The studio</p>
          <h2 id="studio-title">The dance hall</h2>
          <Link className="studio-link" to="/rental">
            See rental rates and photos <Icon name="arrow" size={18} />
          </Link>
        </div>
      </section>
    </main>
  );
}
