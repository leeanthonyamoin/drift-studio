import { Link } from "react-router";

import { publicApi } from "../api";
import { CHAT_ENABLED } from "../lib/chat";
import { num, peso } from "../lib/format";
import { useLoad } from "../lib/useLoad";
import { Icon, Pending } from "./Icon";
import { GALLERY } from "./pages";
import { AskButton, LoadError, PageHead } from "./SiteLayout";

export function RentalPage() {
  const { data, error } = useLoad(publicApi.rental);
  const quoted = data?.events.some((e) => e.includes("quoted on inquiry")) ?? false;

  return (
    <main id="main" className="page">
      <PageHead pageKey="rental" />

      <section className="gallery" aria-label="Studio photos">
        {GALLERY.map((ph, i) => (
          <figure key={ph.file} className={[i === 0 && "is-lead", ph.height > ph.width && "is-tall"].filter(Boolean).join(" ")}>
            <img src={`/photos/gallery/${ph.file}`} width={ph.width} height={ph.height} alt={ph.alt} loading={i === 0 ? undefined : "lazy"} />
            <figcaption>{ph.caption}</figcaption>
          </figure>
        ))}
      </section>

      {error && <LoadError message={error.message} />}

      {data?.venues.map((v) => (
        <div key={v.venue_id}>
          <div className="rent-grid">
            {v.rooms.map((room) => (
              <section className="panel rates" key={room.name}>
                <h2>{room.name} rates</h2>
                <ul className="rate-list" role="list">
                  {room.rates.map((r) => (
                    <li key={r.use}>
                      <span className="rate-use">{r.use}</span>
                      {r.rate_php_per_hour ? (
                        <span className="rate-amt">
                          {peso(r.rate_php_per_hour)}
                          <small>per hour</small>
                        </span>
                      ) : (
                        <span className="rate-amt is-tbc">Not confirmed yet</span>
                      )}
                    </li>
                  ))}
                  {quoted && (
                    <li>
                      <span className="rate-use">Social events</span>
                      <span className="rate-amt is-tbc">Ask for a quote</span>
                    </li>
                  )}
                </ul>
                <dl className="facts">
                  <div>
                    <dt>Size</dt>
                    <dd>{room.size_sqm ? `${room.size_sqm} sqm` : "Not confirmed yet"}</dd>
                  </div>
                  <div>
                    <dt>Capacity</dt>
                    <dd>
                      {room.capacity_pax
                        ? `${room.capacity_is === "maximum" ? "Up to" : "About"} ${room.capacity_pax} people`
                        : "Not confirmed yet"}
                    </dd>
                  </div>
                  <div>
                    <dt>Rental hours</dt>
                    <dd>{v.hours_text ?? "Not confirmed yet"}</dd>
                  </div>
                  {v.minimum_booking_hours != null && (
                    <div>
                      <dt>Minimum booking</dt>
                      <dd>{num(v.minimum_booking_hours)} {v.minimum_booking_hours === 1 ? "hour" : "hours"}</dd>
                    </div>
                  )}
                  {v.minimum_notice_hours != null && (
                    <div>
                      <dt>Book ahead</dt>
                      <dd>{v.minimum_notice_hours ? `At least ${num(v.minimum_notice_hours)} hours` : "Any time, if the date is available"}</dd>
                    </div>
                  )}
                </dl>
                <div className="actions-row">
                  {v.booking_url && (
                    <a className="btn" href={v.booking_url} target="_blank" rel="noopener">
                      Booking page <Icon name="external" size={16} />
                    </a>
                  )}
                  <AskButton className={v.booking_url ? "btn ghost" : "btn"} text={`I'd like to rent the ${room.name}. What do I need to know?`}>
                    <Icon name="chat" size={16} />
                    Ask about renting
                  </AskButton>
                  {!CHAT_ENABLED && !v.booking_url && (
                    <Link className="btn" to="/contact">
                      Contact the studio
                    </Link>
                  )}
                </div>
              </section>
            ))}

            {!!data.inclusions.length && (
              <section className="panel">
                <h2>What's included</h2>
                <ul className="checks" role="list">
                  {data.inclusions.map((i) => (
                    <li key={i}>{i}</li>
                  ))}
                </ul>
              </section>
            )}
          </div>
          <Pending items={v.unknown} />
        </div>
      ))}

      {data && (
        <section className="panel">
          <h2>Rental rules</h2>
          {data.policies.length || data.events.length ? (
            <div className="rules">
              {!!data.events.length && (
                <div>
                  <h3>Events</h3>
                  <ul>
                    {data.events.map((i) => (
                      <li key={i}>{i}</li>
                    ))}
                  </ul>
                </div>
              )}
              {data.policies.map((p) => (
                <div key={p.topic}>
                  <h3>{p.title}</h3>
                  <ul>
                    {p.items.map((i) => (
                      <li key={i}>{i}</li>
                    ))}
                  </ul>
                </div>
              ))}
            </div>
          ) : (
            <p className="muted">The studio hasn't published its rental rules yet.</p>
          )}
          <Pending items={data.policy_unknown} />
        </section>
      )}
    </main>
  );
}
