import { useState } from "react";

import { ownerApi } from "../api";
import { useLoad } from "../lib/useLoad";

export function EmbedPage() {
  const { data } = useLoad(ownerApi.embed);
  const [copied, setCopied] = useState(false);

  async function copy() {
    if (!data) return;
    await navigator.clipboard.writeText(data.snippet);
    setCopied(true);
  }

  return (
    <>
      <h1>Widget embed code</h1>
      <p className="muted">Paste this just before <code>&lt;/body&gt;</code> on any page to show the Drift Studio chat bubble in the bottom-right corner.</p>
      <div className="card pad">
        <pre>{data?.snippet ?? "Loading…"}</pre>
        <div className="actions">
          <button className="primary" type="button" onClick={copy} disabled={!data}>Copy code</button>
          {copied && <span className="muted" role="status">Copied.</span>}
        </div>
      </div>

      <h2>Sites allowed to use it</h2>
      <div className="card pad">
        {data?.allowed_origins.length ? (
          <ul>{data.allowed_origins.map((o) => <li key={o}><code>{o}</code></li>)}</ul>
        ) : (
          <p className="muted" style={{ margin: 0 }}>
            Only this site for now. To embed it elsewhere, list the other site's address in <code>WIDGET_ALLOWED_ORIGINS</code> in the backend's <code>.env</code> (for example{" "}
            <code>https://driftstudio.example</code>) and restart it.
          </p>
        )}
      </div>
    </>
  );
}
