import { publicApi } from "../api";
import { useLoad } from "../lib/useLoad";
import { Icon, Pending } from "./Icon";
import { LoadError, PageHead } from "./SiteLayout";
import { SocialLinks } from "./SocialLinks";

export function ContactPage() {
  const { data, error } = useLoad(publicApi.contact);
  return (
    <main id="main" className="page">
      <PageHead pageKey="contact" />
      {error && <LoadError message={error.message} />}
      {data && (
        <>
          <div className="two-col">
            <section className="panel">
              <h2>Find us</h2>
              {data.address ? (
                <>
                  <p className="big">{data.address}</p>
                  {data.floor && <p className="muted">{data.floor}</p>}
                </>
              ) : (
                <p className="muted">The address isn't confirmed yet.</p>
              )}
              <dl className="facts">
                {(
                  [
                    ["Open", data.hours],
                    ["Landmark", data.landmarks],
                    ["Getting here", data.commute],
                    ["Parking", data.parking],
                  ] as const
                )
                  .filter(([, value]) => value)
                  .map(([name, value]) => (
                    <div key={name}>
                      <dt>{name}</dt>
                      <dd>{value}</dd>
                    </div>
                  ))}
              </dl>
              {data.map_url || data.waze_url ? (
                <div className="actions-row">
                  {data.map_url && (
                    <a className="btn" href={data.map_url} target="_blank" rel="noopener">
                      <Icon name="pin" size={18} /> Google Maps
                    </a>
                  )}
                  {data.waze_url && (
                    <a className="btn ghost" href={data.waze_url} target="_blank" rel="noopener">
                      <Icon name="route" size={18} /> Waze
                    </a>
                  )}
                </div>
              ) : (
                data.map_search && (
                  <p className="hint">
                    <Icon name="pin" size={16} />
                    {data.map_search}
                  </p>
                )
              )}
            </section>

            <section className="panel">
              <h2>Get in touch</h2>
              <ul className="contact-list" role="list">
                {data.phone && (
                  <li>
                    <Icon name="phone" size={18} />
                    <a href={`tel:${data.phone.replace(/\s/g, "")}`}>{data.phone}</a>
                  </li>
                )}
                {data.email && (
                  <li>
                    <Icon name="mail" size={18} />
                    <a href={`mailto:${data.email}`}>{data.email}</a>
                  </li>
                )}
                {data.website && (
                  <li>
                    <Icon name="external" size={18} />
                    <a href={data.website} target="_blank" rel="noopener">
                      {data.website.replace("https://", "").replace(/\/$/, "")}
                    </a>
                  </li>
                )}
              </ul>
              {Object.keys(data.social).length > 0 && (
                <>
                  <h3>{data.handle ?? "Socials"}</h3>
                  <div className="actions-row">
                    <SocialLinks social={data.social} className="social-btn" size={24} />
                  </div>
                </>
              )}
            </section>
          </div>
          <Pending items={data.unknown} />
        </>
      )}
    </main>
  );
}
