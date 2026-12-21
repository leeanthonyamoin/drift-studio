import { Link } from "react-router";

import { publicApi } from "../api";
import { useLoad } from "../lib/useLoad";
import { Icon, SOCIAL_ICONS, socialName as label } from "./Icon";
import { PAGES } from "./pages";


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
          <button type="button" className="foot-ask" onClick={() => window.driftChat?.ask("What does Drift Studio offer?")}>
            <Icon name="chat" size={16} />
            Ask the assistant
          </button>
        </div>

        <nav className="foot-col" aria-label="Footer">
          <h2>Explore</h2>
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
          <h2>Connect</h2>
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
          <h2>Visit</h2>
          {data?.address ? (
            <address>
              {data.address}
              {data.floor && <span>{data.floor}</span>}
            </address>
          ) : (
            <p className="foot-muted">The address isn't confirmed yet.</p>
          )}
          <Link className="foot-more" to="/contact">
            Directions and contact <Icon name="arrow" size={16} />
          </Link>
        </div>
      </div>

      <div className="foot-bar">
        <p>© {year} Drift Studio</p>
        <p className="foot-demo">Demo assistant. Pages are view only. Nothing here is a real booking.</p>
        <div className="foot-end">
          <Link to="/owner">Owner login</Link>
          {social
            .filter(([name]) => SOCIAL_ICONS[name])
            .map(([name, url]) => (
              <a key={name} className="foot-icon" href={url} target="_blank" rel="noopener" aria-label={label(name)}>
                <Icon name={SOCIAL_ICONS[name]} size={20} />
              </a>
            ))}
        </div>
      </div>
    </footer>
  );
}
