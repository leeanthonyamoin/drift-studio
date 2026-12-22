import { useState, type FormEvent } from "react";

import { ownerApi, type AnnouncementIn, type OwnerAnnouncement } from "../api";
import { useLoad } from "../lib/useLoad";
import { useOwner } from "./OwnerLayout";

const today = () => new Date().toLocaleDateString("en-CA"); // YYYY-MM-DD, local

function status(a: OwnerAnnouncement) {
  if (a.active) return <span className="pill on">showing</span>;
  return <span className="pill">{a.starts_on > today() ? "scheduled" : "ended"}</span>;
}

export function AnnouncementsPage() {
  const { run } = useOwner();
  const { data, loading, reload } = useLoad(ownerApi.announcements);
  const [form, setForm] = useState<AnnouncementIn>({ message: "", starts_on: today(), ends_on: "" });

  async function add(e: FormEvent) {
    e.preventDefault();
    if (await run(() => ownerApi.addAnnouncement({ ...form, ends_on: form.ends_on || null }), "Announcement added.")) {
      setForm({ message: "", starts_on: today(), ends_on: "" });
      await reload();
    }
  }

  async function remove(a: OwnerAnnouncement) {
    if (confirm("Remove this announcement?") && (await run(() => ownerApi.removeAnnouncement(a.id), "Announcement removed."))) await reload();
  }

  const rows = data ?? [];
  return (
    <>
      <h1>Announcements</h1>
      <p className="muted">Short notices such as holiday hours or a new workshop. While active, they show on the home page and the assistant mentions them when they're relevant.</p>

      <div className="card pad">
        <h2>Add an announcement</h2>
        <form onSubmit={add}>
          <div style={{ marginBottom: 12 }}>
            <label htmlFor="message">Message</label>
            <textarea id="message" maxLength={500} required placeholder="No classes on Jan 1. Happy new year!" value={form.message} onChange={(e) => setForm({ ...form, message: e.target.value })} />
          </div>
          <div className="grid">
            <div><label htmlFor="starts_on">Show from</label><input id="starts_on" type="date" required value={form.starts_on} onChange={(e) => setForm({ ...form, starts_on: e.target.value })} /></div>
            <div><label htmlFor="ends_on">Until (optional)</label><input id="ends_on" type="date" value={form.ends_on ?? ""} onChange={(e) => setForm({ ...form, ends_on: e.target.value })} /></div>
          </div>
          <div className="actions"><button className="primary">Add announcement</button></div>
        </form>
      </div>

      <h2>All announcements ({rows.length})</h2>
      <div className="card">
        <table>
          <thead>
            <tr><th>Message</th><th>From</th><th>Until</th><th>Status</th><th></th></tr>
          </thead>
          <tbody>
            {rows.map((a) => (
              <tr key={a.id}>
                <td>{a.message}</td>
                <td>{a.starts_on}</td>
                <td>{a.ends_on ?? "until removed"}</td>
                <td>{status(a)}</td>
                <td><button className="danger" type="button" onClick={() => remove(a)}>Remove</button></td>
              </tr>
            ))}
            {!rows.length && <tr><td colSpan={5} className="muted">{loading ? "Loading…" : "No announcements."}</td></tr>}
          </tbody>
        </table>
      </div>
    </>
  );
}
