import { Link } from "react-router";

import { PageHead } from "./SiteLayout";

const WHAT_WE_DO = [
  { title: "Weekly classes", text: "For kids, teens and adults, beginner to advanced." },
  { title: "Zumba", text: "Group Zumba classes." },
  { title: "Rehearsal space", text: "Mirrors, speakers and air conditioning, rented by the hour." },
  { title: "Events and photo shoots", text: "Rent the hall for a dance event, a photo shoot or a video shoot." },
];

/** The studio's story, told by its owner (from the opening post). */
export function AboutPage() {
  return (
    <main id="main" className="page about-page">
      <PageHead pageKey="about" />

      <figure className="story-photo">
        <img src="/photos/about/opening-day.jpg" width={1600} height={1067} alt="Opening day: a crowd of friends and dancers behind the ribbon at the studio's glass doors, with orange, black and white balloons." />
      </figure>

      <section className="story" aria-labelledby="story-title">
        <div>
          <h2 id="story-title">How it started</h2>
          <p>I've been dancing for almost a decade, a lot of it in the streets. I know how it feels to keep rehearsing even when there's a storm.</p>
          <p>That feeling is what inspired me to build Drift Studio, for myself and for every dancer and dance team who struggles to find a place to rehearse.</p>
          <p>Now we have our own studio!</p>
          <p className="story-by">Lee Anthony Amoin, owner</p>
        </div>
        <figure className="studio-frame">
          <img src="/photos/about/opening-talk.jpg" width={1000} height={667} loading="lazy" alt="A speaker with a microphone in front of the Drift Studio sign on opening day." />
        </figure>
      </section>

      <section className="panel" aria-labelledby="do-title">
        <h2 id="do-title">What you can do here</h2>
        <ul className="about-do" role="list">
          {WHAT_WE_DO.map((w) => (
            <li key={w.title}>
              <h3>{w.title}</h3>
              <p>{w.text}</p>
            </li>
          ))}
        </ul>
        <div className="actions-row">
          <Link className="btn" to="/classes">See classes</Link>
          <Link className="btn ghost" to="/rental">Rent the studio</Link>
        </div>
      </section>

      <section className="story is-flipped" aria-labelledby="thanks-title">
        <figure className="studio-frame">
          <img src="/photos/about/opening-crew.jpg" width={1200} height={800} loading="lazy" alt="Dancers, family and friends striking poses under the Drift Studio sign." />
        </figure>
        <div>
          <h2 id="thanks-title">Thank you</h2>
          <p>Thank you, Lord, for turning prayers into reality.</p>
          <p>To my partner, my family and friends, the mentor who guided and motivated me, and my team, Ruthless Comrades: this studio wouldn't be possible without you.</p>
          <Link className="studio-link" to="/contact">
            Contact and directions
          </Link>
        </div>
      </section>

      <figure className="story-photo">
        <img src="/photos/about/opening-sign.jpg" width={1200} height={803} loading="lazy" alt="Four people holding the ribbon under the Drift Studio sign on opening day." />
      </figure>
    </main>
  );
}
