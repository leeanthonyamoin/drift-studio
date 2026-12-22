import { Link } from "react-router";

import { ownerApi, type Lead } from "../api";
import { stamp } from "../lib/format";
import { useLoad } from "../lib/useLoad";
import { useOwner } from "./OwnerLayout";

export function StatusSelect({ lead, statuses, onChange }: { lead: Lead; statuses: string[]; onChange: (status: string) => void }) {
  return (
    <select aria-label="Status" value={lead.status} onChange={(e) => onChange(e.target.value)}>
      {statuses.map((s) => (
        <option key={s} value={s}>
          {s}
        </option>
      ))}
    </select>
  );
}

export function LeadsPage() {
  const { run } = useOwner();
  const summary = useLoad(ownerApi.summary);
  const leads = useLoad(() => ownerApi.leads());
  const convs = useLoad(ownerApi.conversations);

  async function act(action: () => Promise<unknown>, ok: string) {
    if (await run(action, ok)) await Promise.all([summary.reload(), leads.reload(), convs.reload()]);
  }

  const rows = leads.data?.leads ?? [];
  const statuses = leads.data?.statuses ?? [];

  return (
    <>
      <h1>Leads &amp; chat history</h1>
      {summary.data && (
        <div className="stats">
          <div className="stat"><strong>{summary.data.new_leads}</strong><span>new leads</span></div>
          <div className="stat"><strong>{summary.data.class_bookings}</strong><span>class spots booked</span></div>
          <div className="stat"><strong>{summary.data.upcoming_bookings}</strong><span>rentals in the next 60 days</span></div>
          <div className="stat"><strong>{summary.data.upcoming_classes}</strong><span>classes in the next 7 days</span></div>
          <div className="stat"><strong>{summary.data.unanswered_faqs}</strong><span>FAQs with no answer</span></div>
        </div>
      )}
      <p className="note">
        Handoffs and rental requests the assistant saved, with full chat transcripts. Delete personal data when you no longer need it.
        Rental requests can be booked from <Link to="/owner/bookings">Bookings</Link>.
      </p>

      <h2>Leads ({rows.length})</h2>
      <div className="card">
        <table>
          <thead>
            <tr><th>When (UTC)</th><th>Kind</th><th>Name / contact</th><th>Details</th><th>Status</th><th></th></tr>
          </thead>
          <tbody>
            {rows.map((l) => (
              <tr key={l.id}>
                <td className="muted">{stamp(l.created_at)}</td>
                <td>
                  <span className={`pill ${l.kind}`}>{l.kind.replace("_", " ")}</span>
                  {l.handoff_reason && <><br /><span className="muted">{l.handoff_reason.replace("_", " ")}</span></>}
                </td>
                <td>
                  {l.name ?? "—"}
                  <br />
                  <span className="muted">{l.contact ?? "no contact given"}</span>
                </td>
                <td>
                  {l.rental_date && (
                    <>
                      {l.rental_date} {l.start_time} · {l.duration_hours} h · {l.pax} pax · {l.purpose}
                      {l.space_id && ` · ${l.space_id}`}
                      <br />
                    </>
                  )}
                  {l.question && <span>{l.question}</span>}
                  {l.conversation_id && <><br /><Link to={`/owner/conversations/${l.conversation_id}`}>conversation</Link></>}
                </td>
                <td>
                  <StatusSelect lead={l} statuses={statuses} onChange={(s) => act(() => ownerApi.setLeadStatus(l.id, s), "Status updated.")} />
                </td>
                <td>
                  <button className="danger" onClick={() => confirm("Delete this lead?") && act(() => ownerApi.deleteLead(l.id), "Lead deleted.")}>
                    Delete
                  </button>
                </td>
              </tr>
            ))}
            {!rows.length && <tr><td colSpan={6} className="muted">{leads.loading ? "Loading…" : "No leads yet."}</td></tr>}
          </tbody>
        </table>
      </div>

      <h2>Conversations ({convs.data?.length ?? 0})</h2>
      <div className="card">
        <table>
          <thead>
            <tr><th>Last message (UTC)</th><th>Channel</th><th>Turns</th><th>Leads</th><th></th><th></th></tr>
          </thead>
          <tbody>
            {convs.data?.map((c) => (
              <tr key={c.id}>
                <td className="muted">{stamp(c.last_message_at)}</td>
                <td>{c.channel}</td>
                <td>{c.turn_count}</td>
                <td>{c.lead_count}</td>
                <td><Link to={`/owner/conversations/${c.id}`}>open</Link></td>
                <td>
                  <button
                    className="danger"
                    onClick={() => confirm("Delete this conversation and its leads?") && act(() => ownerApi.deleteConversation(c.id), "Conversation deleted.")}
                  >
                    Delete
                  </button>
                </td>
              </tr>
            ))}
            {!convs.data?.length && <tr><td colSpan={6} className="muted">{convs.loading ? "Loading…" : "No conversations yet."}</td></tr>}
          </tbody>
        </table>
      </div>
    </>
  );
}
