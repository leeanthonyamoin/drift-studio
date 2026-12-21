import { useEffect } from "react";
import { Link } from "react-router";

import { publicApi } from "../api";
import { useLoad } from "../lib/useLoad";
import { Icon } from "./Icon";
import { PAGES } from "./pages";

export function HomePage() {
  const { data } = useLoad(publicApi.home);
  useEffect(() => {
    document.title = "Drift Studio";
  }, []);

  return (
    <main id="main" className="home">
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
          {data?.tagline && <p className="tagline">{data.tagline}</p>}
        </div>
      </section>

      <div className="home-body">
        <ul className="tiles" role="list">
          {PAGES.map((p) => (
            <li key={p.key}>
              <Link className="tile" to={p.href}>
                <span className="tile-icon">
                  <Icon name={p.icon} size={24} />
                </span>
                <span className="tile-text">
                  <strong>{p.title}</strong>
                  <span>{p.description}</span>
                </span>
                <Icon name="arrow" size={20} className="icon tile-go" />
              </Link>
            </li>
          ))}
        </ul>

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
      </div>
    </main>
  );
}
