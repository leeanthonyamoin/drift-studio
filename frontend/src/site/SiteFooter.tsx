import { Link } from "react-router";

import { publicApi } from "../api";
import { CHAT_ENABLED } from "../lib/chat";
import { useLoad } from "../lib/useLoad";
import { Icon, socialName as label } from "./Icon";
import { LEGAL_PAGES, PAGES } from "./pages";
import { SocialLinks } from "./SocialLinks";

/** The site footer: page links, socials and contact, where to find the studio, and the demo line. */
export function SiteFooter() {
  const { data } = useLoad(publicApi.contact);
  const social = Object.entries(data?.social ?? {});
  const year = new Date().getFullYear();

  return (
    <footer className="site-foot">
      <div className="foot-inner">
        <div className="foot-brand">
          <Link to="/" aria-label="Drift Studio home">
            <img src="/brand/drift-wordmark-light.png" alt="" width={168} height={52} loading="lazy" />
          </Link>
          <p>Dance classes, workshops, Zumba and studio rental for rehearsals and events.</p>
          {CHAT_ENABLED && (
            <button type="button" className="foot-ask" onClick={() => window.driftChat?.ask("What does Drift Studio offer?")}>
              <Icon name="chat" size={16} />
              Ask the assistant
            </button>
          )}
        </div>

        <nav className="foot-col" aria-label="Footer">
          <h2>Pages</h2>
          <ul role="list">
            <li><Link to="/">Home</Link></li>
            {PAGES.map((p) => (
              <li key={p.key}>
                <Link to={p.href}>{p.title}</Link>
              </li>
            ))}
          </ul>
        </nav>

        <div className="foot-col">
          <h2>Contact</h2>
          <ul role="list">
            {social.map(([name, url]) => (
              <li key={name}>
                <a href={url} target="_blank" rel="noopener">{label(name)}</a>
              </li>
            ))}
            {data?.email && <li><a href={`mailto:${data.email}`}>{data.email}</a></li>}
            {data?.phone && <li><a href={`tel:${data.phone.replace(/\s/g, "")}`}>{data.phone}</a></li>}
          </ul>
        </div>

        <div className="foot-col">
          <h2>Address</h2>
          {data?.address ? (
            <address>
              {data.address}
              {data.floor && <span>{data.floor}</span>}
              {data.hours && <span>Open {data.hours}</span>}
            </address>
          ) : (
            data && <p className="foot-muted">The address isn't confirmed yet.</p>
          )}
          <Link className="foot-more" to="/contact">
            Directions and contact
          </Link>
        </div>
      </div>

      <div className="foot-bar">
        <div className="foot-legal">
          <p>© {year} Drift Studio</p>
          {LEGAL_PAGES.map((p) => (
            <Link key={p.key} to={p.href}>{p.title}</Link>
          ))}
        </div>
        <p className="foot-demo">Demo site. Nothing here is a real booking.</p>
        <div className="foot-end">
          <SocialLinks social={data?.social ?? {}} className="foot-icon" size={20} />
        </div>
      </div>
    </footer>
  );
}
