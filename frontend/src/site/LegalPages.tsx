import type { ReactNode } from "react";
import { Link } from "react-router";

import { PageHead } from "./SiteLayout";

/** Each page has its own date. Change one only when that page's wording changes. */
const PRIVACY_UPDATED = "December 25, 2026";
const TERMS_UPDATED = "December 25, 2026";
const EMAIL = "driftstudioph@gmail.com";

const Email = () => <a href={`mailto:${EMAIL}`}>{EMAIL}</a>;

function Legal({ pageKey, updated, children }: { pageKey: string; updated: string; children: ReactNode }) {
  return (
    <main id="main" className="page">
      <PageHead pageKey={pageKey} />
      <article className="panel legal">
        <p className="muted">Last updated {updated}</p>
        {children}
      </article>
    </main>
  );
}

/** What the site really stores. Check it against backend/app/models.py and src/widget when either changes. */
export function PrivacyPage() {
  return (
    <Legal pageKey="privacy" updated={PRIVACY_UPDATED}>
      <p>
        Drift Studio is closed. This website is a portfolio project run by Lee Anthony Amoin, who is responsible for the information described here. Please don't enter anything
        sensitive: made-up details work just as well for trying the site.
      </p>

      <h2>What the site collects</h2>
      <ul>
        <li><strong>Class bookings:</strong> the name, the mobile number or email, and the number of spots you enter or give to the chat assistant.</li>
        <li>
          <strong>Chat, when it's available:</strong> the messages you send and the replies. If you ask about renting or leave a question for the studio, also the details you
          give, such as your name, contact, date and purpose.
        </li>
        <li>
          <strong>Your IP address, in scrambled form:</strong> used to limit how many requests one visitor can send, and saved with chats. The site's database doesn't store the
          address itself.
        </li>
      </ul>
      <p>The site asks for no payment details, and has no ads or visitor tracking.</p>

      <h2>What it's used for</h2>
      <p>To show how the booking and chat features work, to answer your questions in the chat, and to protect the site from abuse. Your details are not sold or used for marketing.</p>

      <h2>What stays in your browser</h2>
      <p>
        If you use the chat, your browser keeps the recent messages so they're still there on the next page. Pressing "New chat" clears them from your browser, but not from the
        site's database. The only cookie the site sets is for the owner's login.
      </p>

      <h2>Who else handles it</h2>
      <ul>
        <li><strong>Cloudflare, Render and Neon</strong> host the website, its server and its database. They may keep technical logs, which can include your IP address.</li>
        <li><strong>OpenAI</strong> receives chat messages to write the replies.</li>
        <li><strong>Google Fonts</strong> supplies the lettering, so your browser connects to Google when a page loads.</li>
      </ul>
      <p>These companies may process information outside the Philippines, under their own privacy policies.</p>

      <h2>How long it's kept</h2>
      <p>
        Bookings and chats stay until the owner deletes them; there is no automatic deletion date. The records used to limit requests are cleared after about a day, the next
        time the site is used. You can ask for your details to be deleted at any time.
      </p>

      <h2>Your rights</h2>
      <p>
        Under the Philippine Data Privacy Act of 2012, you can ask to see, correct or delete your information, or object to its use. Email <Email /> and include the name and
        contact you entered, so your record can be found. You can also file a complaint with the National Privacy Commission.
      </p>

      <h2>Children</h2>
      <p>If you're under 18, please ask a parent or guardian before entering your details.</p>

      <h2>Changes</h2>
      <p>If this policy changes, the new version will be posted here with a new date.</p>
    </Legal>
  );
}

export function TermsPage() {
  return (
    <Legal pageKey="terms" updated={TERMS_UPDATED}>
      <p>These terms cover your use of this website. By using it, you agree to them. If you don't agree, please don't use the site.</p>

      <h2>This is a portfolio site</h2>
      <p>Drift Studio is closed and no longer offers classes, workshops or rentals. The website stays online to show how it was designed and built.</p>

      <h2>Bookings are not real</h2>
      <ul>
        <li>A class booking or rental request made here is a demo. It doesn't reserve a spot or create a contract, even if the site shows a reference number.</li>
        <li>The site doesn't take payments. Don't send money to anyone because of something you see here.</li>
        <li>Class schedules are samples. Prices, hours and studio policies are shown for the demo only and are not an offer.</li>
      </ul>

      <h2>The chat assistant</h2>
      <p>The chat uses AI and can make mistakes. Don't rely on its answers, and don't share sensitive information with it.</p>

      <h2>Using the site fairly</h2>
      <p>Please don't:</p>
      <ul>
        <li>enter another person's details without their permission</li>
        <li>send harmful, abusive or illegal content</li>
        <li>try to break into the site, overload it or get around its limits</li>
      </ul>
      <p>The owner may delete entries or block access if this happens.</p>

      <h2>Content</h2>
      <p>The Drift Studio name, logo, photos and text belong to their owners. Please ask before reusing them.</p>

      <h2>Links to other sites</h2>
      <p>The site links to services such as Facebook, Google Maps and Waze. Their own terms and policies apply there.</p>

      <h2>No guarantees</h2>
      <p>
        The site is provided as it is. It may be slow, unavailable or out of date, and it may be changed or taken down at any time. As far as the law allows, the owner isn't
        responsible for losses that come from using it.
      </p>

      <h2>Privacy</h2>
      <p>
        The <Link to="/privacy">Privacy Policy</Link> explains what the site collects and how to have it deleted.
      </p>

      <h2>Law and changes</h2>
      <p>Philippine law applies to these terms. If they change, the new version will be posted here with a new date.</p>

      <h2>Questions</h2>
      <p>Email <Email />.</p>
    </Legal>
  );
}
