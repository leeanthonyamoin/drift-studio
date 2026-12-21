import { useNavigate, useParams } from "react-router";

import { ownerApi } from "../api";
import { stamp } from "../lib/format";
import { useLoad } from "../lib/useLoad";
import { useOwner } from "./OwnerLayout";

export function ConversationPage() {
  const { id = "" } = useParams();
  const { run } = useOwner();
  const navigate = useNavigate();
  const { data, error } = useLoad(() => ownerApi.conversation(id), [id]);

  async function remove() {
    if (!confirm("Delete this conversation and its leads?")) return;
    if (await run(() => ownerApi.deleteConversation(id), "Conversation deleted.")) navigate("/owner");
  }

  if (error) return <p className="flash error" role="alert">{error.message}</p>;
  if (!data) return <p className="muted">Loading…</p>;

  return (
    <>
      <h1>
        Conversation <span className="muted">{data.id}</span>
      </h1>
      <p className="muted">
        Channel {data.channel} · started {stamp(data.started_at)} UTC · {data.leads.length} lead(s)
      </p>
      <div className="card">
        <table>
          <thead>
            <tr><th>Who</th><th>Message</th></tr>
          </thead>
          <tbody>
            {data.entries.map((e, i) => (
              <tr key={i}>
                <td className="muted nowrap">
                  {e.role}
                  {e.kind !== "text" && ` · ${e.kind}`}
                </td>
                <td>
                  <pre className={e.role === "tool" || e.role === "system" ? "muted" : undefined}>{e.text}</pre>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="actions">
        <button className="danger" onClick={remove}>
          Delete conversation
        </button>
      </div>
    </>
  );
}
