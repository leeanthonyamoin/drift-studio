import { Link } from "react-router";

import { ownerApi } from "../api";
import { stamp } from "../lib/format";
import { useLoad } from "../lib/useLoad";
import { useOwner } from "./OwnerLayout";

export function DataPage() {
  const { run } = useOwner();
  const { data, reload } = useLoad(ownerApi.dataHealth);

  async function sync() {
    if (await run(ownerApi.sync, "Sync finished.")) await reload();
  }

  if (!data) return <p className="muted">Loading…</p>;
  return (
    <>
      <h1>Data health</h1>
      <p className="note">
        The assistant never states anything listed under "Missing facts". Fill them in on <Link to="/owner/studio">Studio</Link> and <Link to="/owner/faqs">FAQs</Link> so it can
        answer instead of handing off.
      </p>

      <h2>Missing facts ({data.gaps.length})</h2>
      <div className="card">
        <table>
          <thead><tr><th>Where</th><th>What</th></tr></thead>
          <tbody>
            {data.gaps.map((g, i) => <tr key={i}><td>{g.where}</td><td>{g.field}</td></tr>)}
            {!data.gaps.length && <tr><td colSpan={2} className="muted">Nothing missing.</td></tr>}
          </tbody>
        </table>
      </div>

      <h2>Class sync</h2>
      {data.sync_enabled ? (
        <button type="button" onClick={sync}>Sync classes now</button>
      ) : (
        <p className="muted">There is no online store to sync from. Classes come from this site's Classes screen.</p>
      )}
      {!!data.runs.length && (
        <div className="card" style={{ marginTop: 10 }}>
          <table>
            <thead><tr><th>Started (UTC)</th><th>OK</th><th>Parsed</th><th>Unparsed</th><th>Error</th></tr></thead>
            <tbody>
              {data.runs.map((r) => (
                <tr key={r.id}>
                  <td className="muted">{stamp(r.started_at)}</td>
                  <td>{r.ok ? "yes" : "no"}</td>
                  <td>{r.parsed}</td>
                  <td>{r.unparsed}</td>
                  <td className="muted">{r.error ?? ""}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {!!data.unparsed.length && (
        <>
          <h2>Catalog items the parser couldn't read ({data.unparsed.length})</h2>
          <p className="muted">Hidden from visitors. Consistent product titles like <code>STYLE | DEC 27 SUN (1:30PM)</code> would let these show.</p>
          <div className="card">
            <table>
              <thead><tr><th>Product</th><th>Variant title</th><th>Reason</th></tr></thead>
              <tbody>
                {data.unparsed.map((c) => <tr key={c.id}><td>{c.coach_raw}</td><td>{c.title_raw}</td><td className="muted">{c.parse_error}</td></tr>)}
              </tbody>
            </table>
          </div>
        </>
      )}
    </>
  );
}
